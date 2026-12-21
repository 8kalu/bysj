package org.dromara.erp.service;

import org.dromara.common.core.exception.ServiceException;
import org.dromara.common.satoken.utils.LoginHelper;
import org.dromara.erp.domain.PoOrder;
import org.dromara.erp.domain.PoOrderItem;
import org.dromara.erp.domain.PoReceipt;
import org.dromara.erp.domain.PoReceiptItem;
import org.dromara.erp.domain.enums.PoStatus;
import org.dromara.erp.domain.enums.ReceiptStatus;
import org.dromara.erp.domain.enums.StockBizType;
import org.dromara.erp.mapper.MdItemMapper;
import org.dromara.erp.mapper.MdSupplierMapper;
import org.dromara.erp.mapper.PoOrderItemMapper;
import org.dromara.erp.mapper.PoOrderMapper;
import org.dromara.erp.mapper.PoReceiptItemMapper;
import org.dromara.erp.mapper.PoReceiptMapper;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * 采购单据状态机单元测试
 *
 * <p>覆盖三个核心事务的约束：状态流转合法性、超收拦截、关闭前置条件。</p>
 *
 * @author erp
 */
@ExtendWith(MockitoExtension.class)
class PurchaseFlowTest {

    @Mock
    private PoOrderMapper orderMapper;
    @Mock
    private PoOrderItemMapper orderItemMapper;
    @Mock
    private PoReceiptMapper receiptMapper;
    @Mock
    private PoReceiptItemMapper receiptItemMapper;
    @Mock
    private MdSupplierMapper supplierMapper;
    @Mock
    private MdItemMapper mdItemMapper;
    @Mock
    private InvStockService invStockService;
    @Mock
    private PurchaseOrderService purchaseOrderService;

    @InjectMocks
    private PurchaseOrderService orderService;

    /* ---------------- 事务一：订单审核 ---------------- */

    @Test
    @DisplayName("非草稿状态不允许审核")
    void auditShouldRejectNonDraft() {
        PoOrder order = order("1");
        when(orderMapper.selectById(1L)).thenReturn(order);

        ServiceException ex = assertThrows(ServiceException.class, () -> orderService.audit(1L));
        assertEquals(true, ex.getMessage().contains("只有草稿状态"));
        verify(orderMapper, never()).updateById(any(PoOrder.class));
    }

    @Test
    @DisplayName("草稿审核通过后状态变为已审核")
    void auditShouldSetAudited() {
        PoOrder order = order("0");
        when(orderMapper.selectById(1L)).thenReturn(order);
        when(orderItemMapper.selectByOrderId(1L)).thenReturn(List.of(item(1L, 100, 0)));

        try (MockedStatic<LoginHelper> ignored = mockStatic(LoginHelper.class)) {
            ignored.when(LoginHelper::getUserId).thenReturn(9L);
            orderService.audit(1L);
        }

        assertEquals(PoStatus.AUDITED.getCode(), order.getStatus());
        assertEquals(9L, order.getAuditorId());
        verify(orderMapper).updateById(order);
    }

    /* ---------------- 事务三：订单关闭 ---------------- */

    @Test
    @DisplayName("存在未过账入库单时不允许关闭订单")
    void closeShouldRejectWhenDraftReceiptExists() {
        PoOrder order = order("1");
        when(orderMapper.selectById(1L)).thenReturn(order);
        when(receiptMapper.countDraftByOrderId(1L)).thenReturn(1);

        ServiceException ex = assertThrows(ServiceException.class, () -> orderService.close(1L));
        assertEquals(true, ex.getMessage().contains("未过账"));
        verify(orderMapper, never()).updateById(any(PoOrder.class));
    }

    @Test
    @DisplayName("无未过账入库单时可以关闭")
    void closeShouldWork() {
        PoOrder order = order("2");
        when(orderMapper.selectById(1L)).thenReturn(order);
        when(receiptMapper.countDraftByOrderId(1L)).thenReturn(0);

        orderService.close(1L);

        assertEquals(PoStatus.CLOSED.getCode(), order.getStatus());
        verify(orderMapper).updateById(order);
    }

    /* ---------------- 状态刷新 ---------------- */

    @Test
    @DisplayName("部分入库刷新为状态 2")
    void refreshShouldSetPartial() {
        PoOrder order = order("1");
        when(orderMapper.selectById(1L)).thenReturn(order);
        when(orderItemMapper.selectByOrderId(1L)).thenReturn(List.of(item(1L, 100, 40)));

        orderService.refreshStatus(1L);

        assertEquals(PoStatus.PARTIAL.getCode(), order.getStatus());
    }

    @Test
    @DisplayName("收满刷新为状态 3")
    void refreshShouldSetDone() {
        PoOrder order = order("2");
        when(orderMapper.selectById(1L)).thenReturn(order);
        when(orderItemMapper.selectByOrderId(1L)).thenReturn(List.of(item(1L, 100, 100)));

        orderService.refreshStatus(1L);

        assertEquals(PoStatus.DONE.getCode(), order.getStatus());
    }

    /* ---------------- 事务二：入库过账 ---------------- */

    @Test
    @DisplayName("重复过账被拒绝")
    void postShouldRejectPostedReceipt() {
        PoReceipt receipt = receipt("1");
        when(receiptMapper.selectById(1L)).thenReturn(receipt);

        PurchaseReceiptService receiptService = receiptService();
        ServiceException ex = assertThrows(ServiceException.class, () -> receiptService.post(1L));
        assertEquals(true, ex.getMessage().contains("已过账"));
        verify(invStockService, never()).change(anyLong(), anyLong(), any(), any(), any(), any(), any());
    }

    @Test
    @DisplayName("实收数量超过剩余可入库数量被拒绝")
    void postShouldRejectOverReceipt() {
        PoReceipt receipt = receipt("0");
        PoOrder order = order("1");
        when(receiptMapper.selectById(1L)).thenReturn(receipt);
        when(orderMapper.selectById(any())).thenReturn(order);
        when(orderMapper.selectByIdForUpdate(any())).thenReturn(order);
        when(receiptItemMapper.selectByReceiptId(1L)).thenReturn(List.of(receiptItem(200)));
        when(orderItemMapper.selectByIdForUpdate(1L)).thenReturn(item(1L, 100, 0));

        PurchaseReceiptService receiptService = receiptService();
        ServiceException ex = assertThrows(ServiceException.class, () -> receiptService.post(1L));
        assertEquals(true, ex.getMessage().contains("超过可入库数量"));
        verify(invStockService, never()).change(anyLong(), anyLong(), any(), any(), any(), any(), any());
    }

    @Test
    @DisplayName("正常过账：库存增加、已收数量累加、入库单置为已过账")
    void postShouldApplyStockAndStatus() {
        PoReceipt receipt = receipt("0");
        PoOrder order = order("1");
        when(receiptMapper.selectById(1L)).thenReturn(receipt);
        when(orderMapper.selectById(any())).thenReturn(order);
        when(orderMapper.selectByIdForUpdate(any())).thenReturn(order);
        when(receiptItemMapper.selectByReceiptId(1L)).thenReturn(List.of(receiptItem(100)));
        when(orderItemMapper.selectByIdForUpdate(1L)).thenReturn(item(1L, 100, 0));

        PurchaseReceiptService receiptService = receiptService();
        try (MockedStatic<LoginHelper> ignored = mockStatic(LoginHelper.class)) {
            ignored.when(LoginHelper::getUserId).thenReturn(9L);
            receiptService.post(1L);
        }

        verify(invStockService).change(eq(500L), eq(700L), any(), eq(StockBizType.PURCHASE_IN),
            eq("RC001"), eq(new BigDecimal("100")), eq(9L));
        verify(orderItemMapper).addReceivedQty(1L, new BigDecimal("100"));

        ArgumentCaptor<PoReceipt> captor = ArgumentCaptor.forClass(PoReceipt.class);
        verify(receiptMapper).updateById(captor.capture());
        assertEquals(ReceiptStatus.POSTED.getCode(), captor.getValue().getStatus());
    }

    /* ---------------- 构造测试数据 ---------------- */

    private PurchaseReceiptService receiptService() {
        // M2-04 起构造函数多一个 MdItemMapper（无单建单校验物料存在），Mockito 测试传 null 即可
        return new PurchaseReceiptService(receiptMapper, receiptItemMapper, orderMapper,
            orderItemMapper, null, null, invStockService, purchaseOrderService, null);
    }

    private PoOrder order(String status) {
        PoOrder o = new PoOrder();
        o.setId(1L);
        o.setOrderNo("PO001");
        o.setStatus(status);
        return o;
    }

    private PoOrderItem item(Long id, long qty, long received) {
        PoOrderItem i = new PoOrderItem();
        i.setId(id);
        i.setOrderId(1L);
        i.setLineNo(1);
        i.setItemId(500L);
        i.setQty(BigDecimal.valueOf(qty));
        i.setReceivedQty(BigDecimal.valueOf(received));
        i.setPrice(BigDecimal.ONE);
        return i;
    }

    private PoReceipt receipt(String status) {
        PoReceipt r = new PoReceipt();
        r.setId(1L);
        r.setReceiptNo("RC001");
        r.setOrderId(1L);
        r.setWarehouseId(700L);
        r.setStatus(status);
        return r;
    }

    private PoReceiptItem receiptItem(long realQty) {
        PoReceiptItem i = new PoReceiptItem();
        i.setId(10L);
        i.setReceiptId(1L);
        i.setOrderItemId(1L);
        i.setItemId(500L);
        i.setShouldQty(BigDecimal.valueOf(100));
        i.setRealQty(BigDecimal.valueOf(realQty));
        return i;
    }
}
