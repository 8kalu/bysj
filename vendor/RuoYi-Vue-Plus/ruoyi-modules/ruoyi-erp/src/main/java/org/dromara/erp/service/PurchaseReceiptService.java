package org.dromara.erp.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.exception.ServiceException;
import org.dromara.common.core.utils.StringUtils;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.satoken.utils.LoginHelper;
import org.dromara.erp.domain.MdWarehouse;
import org.dromara.erp.domain.PoOrder;
import org.dromara.erp.domain.PoOrderItem;
import org.dromara.erp.domain.PoReceipt;
import org.dromara.erp.domain.PoReceiptItem;
import org.dromara.erp.domain.bo.ReceiptItemBo;
import org.dromara.erp.domain.bo.ReceiptSaveBo;
import org.dromara.erp.domain.bo.UnorderedDocItemBo;
import org.dromara.erp.domain.bo.UnorderedReceiptBo;
import org.dromara.erp.domain.enums.PoStatus;
import org.dromara.erp.domain.enums.ReceiptStatus;
import org.dromara.erp.domain.enums.StockBizType;
import org.dromara.erp.mapper.MdItemMapper;
import org.dromara.erp.mapper.MdWarehouseMapper;
import org.dromara.erp.mapper.PoOrderItemMapper;
import org.dromara.erp.mapper.PoOrderMapper;
import org.dromara.erp.mapper.PoReceiptItemMapper;
import org.dromara.erp.mapper.PoReceiptMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 采购入库服务
 *
 * <p>核心是 {@link #post}：一个事务里同时动五张表——
 * 入库明细、订单明细已收数、订单状态、库存余额、库存流水。
 * 任何一步失败都要整体回滚，否则就会"账实不符"。</p>
 *
 * <p>M2-04：{@code orderId == null} 的无单入库走 {@link #createUnordered} +
 * {@link #postUnordered}，只动库存，不碰订单表。</p>
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class PurchaseReceiptService {

    private final PoReceiptMapper receiptMapper;
    private final PoReceiptItemMapper receiptItemMapper;
    private final PoOrderMapper orderMapper;
    private final PoOrderItemMapper orderItemMapper;
    private final MdWarehouseMapper warehouseMapper;
    private final MdItemMapper itemMapper;
    private final InvStockService invStockService;
    private final PurchaseOrderService purchaseOrderService;
    private final ErpNoGenerator noGenerator;

    /**
     * 创建无单入库单（草稿，M2-04 方案 B 独立入口）。
     *
     * <p>与按单入库的区别：不查订单、不锁订单行、不校验待收数量，
     * 明细 {@code order_item_id} 留空；无约定数量，{@code should_qty = real_qty}。</p>
     */
    @Transactional(rollbackFor = Exception.class)
    public Long createUnordered(UnorderedReceiptBo bo) {
        MdWarehouse warehouse = warehouseMapper.selectById(bo.getWarehouseId());
        if (warehouse == null) {
            throw new ServiceException("仓库不存在");
        }
        Map<Long, BigDecimal> merged = mergeUnorderedItems(bo.getItems());

        PoReceipt receipt = new PoReceipt();
        receipt.setReceiptNo(noGenerator.receiptNo());
        receipt.setWarehouseId(bo.getWarehouseId());
        receipt.setReceiptDate(bo.getReceiptDate());
        receipt.setStatus(ReceiptStatus.DRAFT.getCode());
        receipt.setOperatorId(LoginHelper.getUserId());
        receipt.setRemark(bo.getRemark());
        receiptMapper.insert(receipt);

        for (Map.Entry<Long, BigDecimal> e : merged.entrySet()) {
            PoReceiptItem item = new PoReceiptItem();
            item.setReceiptId(receipt.getId());
            item.setItemId(e.getKey());
            item.setShouldQty(e.getValue());
            item.setRealQty(e.getValue());
            receiptItemMapper.insert(item);
        }
        return receipt.getId();
    }

    /**
     * 校验并合并无单明细：物料必须存在、数量 &gt; 0，同一物料多行合并数量（保序）。
     */
    private Map<Long, BigDecimal> mergeUnorderedItems(List<UnorderedDocItemBo> items) {
        Map<Long, BigDecimal> merged = new LinkedHashMap<>();
        for (UnorderedDocItemBo it : items) {
            if (it.getItemId() == null || itemMapper.selectById(it.getItemId()) == null) {
                throw new ServiceException("物料不存在：" + it.getItemId());
            }
            if (it.getQty() == null || it.getQty().signum() <= 0) {
                throw new ServiceException("数量必须大于 0");
            }
            merged.merge(it.getItemId(), it.getQty(), BigDecimal::add);
        }
        return merged;
    }

    /**
     * 创建入库单（草稿），此时不动库存。
     */
    @Transactional(rollbackFor = Exception.class)
    public Long create(ReceiptSaveBo bo) {
        PoOrder order = orderMapper.selectById(bo.getOrderId());
        if (order == null) {
            throw new ServiceException("采购订单不存在");
        }
        if (!PoStatus.receivable(order.getStatus())) {
            throw new ServiceException("订单当前状态不允许入库：" + order.getOrderNo());
        }
        MdWarehouse warehouse = warehouseMapper.selectById(bo.getWarehouseId());
        if (warehouse == null) {
            throw new ServiceException("仓库不存在");
        }

        PoReceipt receipt = new PoReceipt();
        receipt.setReceiptNo(noGenerator.receiptNo());
        receipt.setOrderId(bo.getOrderId());
        receipt.setWarehouseId(bo.getWarehouseId());
        receipt.setReceiptDate(bo.getReceiptDate());
        receipt.setStatus(ReceiptStatus.DRAFT.getCode());
        receipt.setOperatorId(LoginHelper.getUserId());
        receipt.setRemark(bo.getRemark());
        receiptMapper.insert(receipt);

        for (ReceiptItemBo it : bo.getItems()) {
            PoOrderItem orderItem = orderItemMapper.selectById(it.getOrderItemId());
            if (orderItem == null || !orderItem.getOrderId().equals(order.getId())) {
                throw new ServiceException("入库明细与订单不匹配：" + it.getOrderItemId());
            }
            BigDecimal remain = remainOf(orderItem);
            if (it.getRealQty().compareTo(remain) > 0) {
                throw new ServiceException("物料 " + orderItem.getItemId() + " 实收数量超过可入库数量（剩余 " + remain + "）");
            }
            PoReceiptItem item = new PoReceiptItem();
            item.setReceiptId(receipt.getId());
            item.setOrderItemId(orderItem.getId());
            item.setItemId(orderItem.getItemId());
            item.setShouldQty(remain);
            item.setRealQty(it.getRealQty());
            item.setDiffReason(it.getDiffReason());
            receiptItemMapper.insert(item);
        }
        return receipt.getId();
    }

    /**
     * 事务二：入库过账（核心，五张表一个事务）
     *
     * <p>M2-04：无单单在最前面早返回，原有按单代码路径一字未改。</p>
     */
    @Transactional(rollbackFor = Exception.class)
    public void post(Long receiptId) {
        PoReceipt receipt = receiptMapper.selectById(receiptId);
        if (receipt == null) {
            throw new ServiceException("入库单不存在");
        }
        if (receipt.getOrderId() == null) {
            postUnordered(receiptId, receipt);
            return;
        }
        if (ReceiptStatus.isPosted(receipt.getStatus())) {
            throw new ServiceException("入库单已过账，不能重复过账");
        }

        // 数据权限校验：看不到该订单就不允许过账（加锁查询本身不做过滤）
        if (orderMapper.selectById(receipt.getOrderId()) == null) {
            throw new ServiceException("无权操作该采购订单");
        }

        // 锁住订单行，防止并发过账把状态改乱
        PoOrder order = orderMapper.selectByIdForUpdate(receipt.getOrderId());
        if (order == null) {
            throw new ServiceException("采购订单不存在");
        }
        if (!PoStatus.receivable(order.getStatus())) {
            throw new ServiceException("订单当前状态不允许入库：" + order.getOrderNo());
        }

        List<PoReceiptItem> items = receiptItemMapper.selectByReceiptId(receiptId);
        if (items.isEmpty()) {
            throw new ServiceException("入库单没有明细，不能过账");
        }

        Long operatorId = LoginHelper.getUserId();
        for (PoReceiptItem it : items) {
            PoOrderItem orderItem = orderItemMapper.selectByIdForUpdate(it.getOrderItemId());
            if (orderItem == null || !orderItem.getOrderId().equals(order.getId())) {
                throw new ServiceException("入库明细与订单不匹配：" + it.getOrderItemId());
            }
            BigDecimal realQty = nz(it.getRealQty());
            if (realQty.signum() <= 0) {
                throw new ServiceException("实收数量必须大于 0");
            }
            BigDecimal remain = remainOf(orderItem);
            if (realQty.compareTo(remain) > 0) {
                throw new ServiceException("物料 " + orderItem.getItemId() + " 实收数量超过可入库数量（剩余 " + remain + "）");
            }

            // 1) 库存增加 + 流水（内部加锁并校验）
            invStockService.change(orderItem.getItemId(), receipt.getWarehouseId(), null,
                StockBizType.PURCHASE_IN, receipt.getReceiptNo(), realQty, operatorId);

            // 2) 订单明细累加已收数量
            orderItemMapper.addReceivedQty(orderItem.getId(), realQty);
        }

        // 3) 刷新订单状态（部分入库 / 全部入库）
        purchaseOrderService.refreshStatus(order.getId());

        // 4) 入库单置为已过账
        receipt.setStatus(ReceiptStatus.POSTED.getCode());
        receipt.setPostTime(new Date());
        receiptMapper.updateById(receipt);
    }

    /**
     * 无单入库过账（M2-04）：只改库存 + 写流水，不碰任何订单表。
     *
     * <p>单据行锁防止并发重复过账；入口的 {@code selectById}（带数据权限）已完成可见性校验。</p>
     */
    private void postUnordered(Long receiptId, PoReceipt receipt) {
        PoReceipt locked = receiptMapper.selectByIdForUpdate(receiptId);
        if (locked == null || !ReceiptStatus.DRAFT.getCode().equals(locked.getStatus())) {
            throw new ServiceException("入库单已过账或已红冲，不能重复过账");
        }
        List<PoReceiptItem> items = receiptItemMapper.selectByReceiptId(receiptId);
        if (items.isEmpty()) {
            throw new ServiceException("入库单没有明细，不能过账");
        }
        Long operatorId = LoginHelper.getUserId();
        for (PoReceiptItem it : items) {
            BigDecimal qty = nz(it.getRealQty());
            if (qty.signum() <= 0) {
                throw new ServiceException("实收数量必须大于 0");
            }
            invStockService.change(it.getItemId(), receipt.getWarehouseId(), null,
                StockBizType.PURCHASE_IN, receipt.getReceiptNo(), qty, operatorId);
        }
        receipt.setStatus(ReceiptStatus.POSTED.getCode());
        receipt.setPostTime(new Date());
        receiptMapper.updateById(receipt);
    }

    /**
     * 分页查询入库单（按创建部门 / 创建人做行级数据权限过滤）
     */
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public PageResult<PoReceipt> queryPage(String receiptNo, Long orderId, String status, PageQuery pageQuery) {
        LambdaQueryWrapper<PoReceipt> lqw = Wrappers.lambdaQuery();
        lqw.like(StringUtils.isNotBlank(receiptNo), PoReceipt::getReceiptNo, receiptNo);
        lqw.eq(orderId != null, PoReceipt::getOrderId, orderId);
        lqw.eq(StringUtils.isNotBlank(status), PoReceipt::getStatus, status);
        lqw.orderByDesc(PoReceipt::getCreateTime);
        Page<PoReceipt> page = receiptMapper.selectPage(pageQuery.build(), lqw);
        return PageResult.build(page.getRecords(), page.getTotal());
    }

    /**
     * 入库单明细（带可见性校验）
     */
    public List<PoReceiptItem> queryItems(Long receiptId) {
        if (receiptMapper.selectById(receiptId) == null) {
            throw new ServiceException("无权查看该入库单");
        }
        return receiptItemMapper.selectByReceiptId(receiptId);
    }

    private static BigDecimal remainOf(PoOrderItem item) {
        return nz(item.getQty()).subtract(nz(item.getReceivedQty()));
    }

    private static BigDecimal nz(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }

    /**
     * 红冲入库单：扣回库存 → 回退订单行 → 刷新订单状态 → 原单置已红冲。
     * 无单入库（orderId 为空）只回退库存。
     */
    @Transactional(rollbackFor = Exception.class)
    public void reverse(Long receiptId, String reason, String reverseType) {
        PoReceipt receipt = receiptMapper.selectById(receiptId);
        if (receipt == null) {
            throw new ServiceException("入库单不存在或无权操作");
        }
        if (!"1".equals(receipt.getStatus())) {
            if ("2".equals(receipt.getStatus())) {
                throw new ServiceException("该入库单已红冲，不能重复红冲");
            }
            throw new ServiceException("只有已过账的入库单才能红冲");
        }
        if (reason == null || reason.trim().isEmpty()) {
            throw new ServiceException("请填写红冲原因");
        }
        if (!"MISTAKE".equals(reverseType) && !"RETURN".equals(reverseType)) {
            throw new ServiceException("请选择红冲类型：MISTAKE 纠正错误 / RETURN 客户退货");
        }
        Long operatorId = LoginHelper.getUserId();
        List<PoReceiptItem> items = receiptItemMapper.selectByReceiptId(receiptId);
        for (PoReceiptItem it : items) {
            BigDecimal realQty = it.getRealQty() == null ? BigDecimal.ZERO : it.getRealQty();
            if (realQty.signum() <= 0) {
                continue;
            }
            invStockService.change(it.getItemId(), receipt.getWarehouseId(), null,
                StockBizType.PURCHASE_REVERSE, receipt.getReceiptNo(), realQty.negate(), operatorId, null);
            if (receipt.getOrderId() != null && it.getOrderItemId() != null) {
                orderItemMapper.addReceivedQty(it.getOrderItemId(), realQty.negate());
            }
        }
        if (receipt.getOrderId() != null) {
            purchaseOrderService.refreshStatus(receipt.getOrderId());
        }
        receipt.setStatus("2");
        receipt.setReverseTime(new java.util.Date());
        receipt.setReverseBy(operatorId);
        receipt.setReverseReason(reason.trim());
        receipt.setReverseType(reverseType);
        receiptMapper.updateById(receipt);
    }
}
