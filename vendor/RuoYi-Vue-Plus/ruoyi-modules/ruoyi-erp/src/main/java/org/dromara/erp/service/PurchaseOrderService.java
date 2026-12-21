package org.dromara.erp.service;

import cn.hutool.crypto.SecureUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.exception.ServiceException;
import org.dromara.common.core.utils.StringUtils;
import org.dromara.common.json.utils.JsonUtils;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.satoken.utils.LoginHelper;
import org.dromara.erp.domain.MdItem;
import org.dromara.erp.domain.MdSupplier;
import org.dromara.erp.domain.PoOrder;
import org.dromara.erp.domain.PoOrderItem;
import org.dromara.erp.domain.bo.PoOrderItemBo;
import org.dromara.erp.domain.bo.PoOrderSaveBo;
import org.dromara.erp.domain.enums.PoStatus;
import org.dromara.erp.domain.vo.PoConfirmationVo;
import org.dromara.erp.domain.vo.PurchaseAmountVo;
import org.dromara.erp.mapper.MdItemMapper;
import org.dromara.erp.mapper.MdSupplierMapper;
import org.dromara.erp.mapper.PoCreateRequestMapper;
import org.dromara.erp.mapper.PoOrderItemMapper;
import org.dromara.erp.mapper.PoOrderMapper;
import org.dromara.erp.mapper.PoReceiptMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.YearMonth;
import java.util.Date;
import java.util.List;
import java.util.Objects;

/**
 * 采购订单服务
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class PurchaseOrderService {

    private static final int SCALE = 4;

    private final PoOrderMapper orderMapper;
    private final PoOrderItemMapper orderItemMapper;
    private final PoReceiptMapper receiptMapper;
    private final MdSupplierMapper supplierMapper;
    private final MdItemMapper mdItemMapper;
    private final ErpNoGenerator noGenerator;
    private final PoCreateRequestMapper createRequestMapper;

    /**
     * 创建采购订单（草稿）。
     */
    @Transactional(rollbackFor = Exception.class)
    public Long create(PoOrderSaveBo bo) {
        return insertOrder(bo);
    }

    /** 接受有请求号的建单，同时兼容原有不传请求号的调用。 */
    @Transactional(rollbackFor = Exception.class)
    public Long create(PoOrderSaveBo bo, String requestId, String sessionId) {
        if (requestId == null) {
            return insertOrder(bo);
        }
        Long userId = LoginHelper.getUserId();
        String payloadHash = SecureUtil.sha256(JsonUtils.toJsonString(bo));
        createRequestMapper.reserve(requestId, userId, payloadHash, sessionId);
        PoCreateRequestMapper.RequestEntry request = createRequestMapper.findForUpdate(requestId);
        if (!userId.equals(request.userId()) || !payloadHash.equals(request.payloadHash())
            || !Objects.equals(sessionId, request.sessionId())) {
            throw new ServiceException("该建单请求号已使用，提交人或订单内容不同", 409);
        }
        if (request.orderId() != null) {
            return request.orderId();
        }
        Long orderId = insertOrder(bo);
        createRequestMapper.complete(requestId, orderId);
        return orderId;
    }

    public PoConfirmationVo findConfirmation(String requestId) {
        return createRequestMapper.findConfirmation(requestId, LoginHelper.getUserId());
    }

    private Long insertOrder(PoOrderSaveBo bo) {
        MdSupplier supplier = supplierMapper.selectById(bo.getSupplierId());
        if (supplier == null) {
            throw new ServiceException("供应商不存在");
        }
        if ("1".equals(supplier.getStatus())) {
            throw new ServiceException("供应商已停用：" + supplier.getSupplierName());
        }

        BigDecimal totalQty = BigDecimal.ZERO;
        BigDecimal totalAmount = BigDecimal.ZERO;
        for (PoOrderItemBo it : bo.getItems()) {
            MdItem item = mdItemMapper.selectById(it.getItemId());
            if (item == null) {
                throw new ServiceException("物料不存在：" + it.getItemId());
            }
            if ("1".equals(item.getStatus())) {
                throw new ServiceException("物料已停用：" + item.getItemName());
            }
            totalQty = totalQty.add(it.getQty());
            totalAmount = totalAmount.add(lineAmount(it.getQty(), it.getPrice()));
        }

        // M2-06：外币订单必须显式录入有效汇率，CNY 才允许缺省按 1 处理
        BigDecimal rate = ErpRateRule.resolve(bo.getCurrency(), supplier.getCurrency(), bo.getExchangeRate());
        PoOrder order = new PoOrder();
        order.setOrderNo(noGenerator.orderNo());
        order.setSupplierId(bo.getSupplierId());
        order.setOrderDate(bo.getOrderDate());
        order.setExpectDate(bo.getExpectDate());
        order.setStatus(PoStatus.DRAFT.getCode());
        order.setTotalQty(totalQty);
        order.setTotalAmount(totalAmount);
        order.setCurrency(StringUtils.isBlank(bo.getCurrency()) ? supplier.getCurrency() : bo.getCurrency());
        order.setExchangeRate(rate);
        order.setAmountBase(totalAmount.multiply(rate).setScale(SCALE, RoundingMode.HALF_UP));
        order.setRemark(bo.getRemark());
        orderMapper.insert(order);

        int lineNo = 1;
        for (PoOrderItemBo it : bo.getItems()) {
            PoOrderItem item = new PoOrderItem();
            item.setOrderId(order.getId());
            item.setLineNo(lineNo++);
            item.setItemId(it.getItemId());
            item.setQty(it.getQty());
            item.setPrice(it.getPrice());
            item.setAmount(lineAmount(it.getQty(), it.getPrice()));
            item.setExpectDate(it.getExpectDate() == null ? bo.getExpectDate() : it.getExpectDate());
            item.setReceivedQty(BigDecimal.ZERO);
            orderItemMapper.insert(item);
        }
        return order.getId();
    }

    /**
     * 事务一：订单审核（0 草稿 → 1 已审核）
     */
    @Transactional(rollbackFor = Exception.class)
    public void audit(Long id) {
        PoOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw new ServiceException("采购订单不存在");
        }
        if (!PoStatus.DRAFT.getCode().equals(order.getStatus())) {
            throw new ServiceException("只有草稿状态的订单可以审核，当前状态：" + label(order.getStatus()));
        }
        List<PoOrderItem> items = orderItemMapper.selectByOrderId(id);
        if (items.isEmpty()) {
            throw new ServiceException("订单没有明细，不能审核");
        }
        for (PoOrderItem it : items) {
            if (it.getQty() == null || it.getQty().signum() <= 0) {
                throw new ServiceException("第 " + it.getLineNo() + " 行数量必须大于 0");
            }
            if (it.getPrice() == null || it.getPrice().signum() < 0) {
                throw new ServiceException("第 " + it.getLineNo() + " 行单价不能为负");
            }
        }
        order.setStatus(PoStatus.AUDITED.getCode());
        order.setAuditorId(LoginHelper.getUserId());
        order.setAuditTime(new Date());
        orderMapper.updateById(order);
    }

    /**
     * 事务三：订单关闭
     *
     * <p>存在未过账入库单时不允许关闭，避免"僵尸单据"。</p>
     */
    @Transactional(rollbackFor = Exception.class)
    public void close(Long id) {
        PoOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw new ServiceException("采购订单不存在");
        }
        if (PoStatus.CLOSED.getCode().equals(order.getStatus())) {
            throw new ServiceException("订单已关闭");
        }
        if (receiptMapper.countDraftByOrderId(id) > 0) {
            throw new ServiceException("存在未过账的入库单，不能关闭订单");
        }
        order.setStatus(PoStatus.CLOSED.getCode());
        order.setCloseTime(new Date());
        orderMapper.updateById(order);
    }

    /**
     * 按入库进度刷新订单状态（由入库过账调用，必须在同一事务内）。
     */
    @Transactional(rollbackFor = Exception.class)
    public void refreshStatus(Long orderId) {
        PoOrder order = orderMapper.selectById(orderId);
        if (order == null || PoStatus.CLOSED.getCode().equals(order.getStatus())) {
            return;
        }
        List<PoOrderItem> items = orderItemMapper.selectByOrderId(orderId);
        BigDecimal total = BigDecimal.ZERO;
        BigDecimal received = BigDecimal.ZERO;
        for (PoOrderItem it : items) {
            total = total.add(nz(it.getQty()));
            received = received.add(nz(it.getReceivedQty()));
        }
        String status;
        if (received.signum() <= 0) {
            status = PoStatus.AUDITED.getCode();
        } else if (received.compareTo(total) < 0) {
            status = PoStatus.PARTIAL.getCode();
        } else {
            status = PoStatus.DONE.getCode();
        }
        order.setStatus(status);
        orderMapper.updateById(order);
    }

    /**
     * 分页查询采购订单（按创建部门 / 创建人做行级数据权限过滤）
     */
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public PageResult<PoOrder> queryPage(String orderNo, Long supplierId, String status, PageQuery pageQuery) {
        LambdaQueryWrapper<PoOrder> lqw = Wrappers.lambdaQuery();
        lqw.like(StringUtils.isNotBlank(orderNo), PoOrder::getOrderNo, orderNo);
        lqw.eq(supplierId != null, PoOrder::getSupplierId, supplierId);
        lqw.eq(StringUtils.isNotBlank(status), PoOrder::getStatus, status);
        lqw.orderByDesc(PoOrder::getCreateTime);
        Page<PoOrder> page = orderMapper.selectPage(pageQuery.build(), lqw);
        return PageResult.build(page.getRecords(), page.getTotal());
    }

    public PurchaseAmountVo approvedAmount(YearMonth period) {
        if (period == null) {
            return orderMapper.approvedAmount(null, null);
        }
        return orderMapper.approvedAmount(period.atDay(1), period.plusMonths(1).atDay(1));
    }

    /**
     * 订单明细（带可见性校验）
     */
    public List<PoOrderItem> queryItems(Long orderId) {
        if (orderMapper.selectById(orderId) == null) {
            throw new ServiceException("无权查看该采购订单");
        }
        return orderItemMapper.selectByOrderId(orderId);
    }

    private static BigDecimal lineAmount(BigDecimal qty, BigDecimal price) {
        return qty.multiply(price).setScale(SCALE, RoundingMode.HALF_UP);
    }

    private static BigDecimal nz(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }

    private static String label(String code) {
        PoStatus s = PoStatus.of(code);
        return s == null ? code : s.getLabel();
    }
}
