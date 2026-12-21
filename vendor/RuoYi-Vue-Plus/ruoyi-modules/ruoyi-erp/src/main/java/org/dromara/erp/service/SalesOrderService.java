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
import org.dromara.erp.domain.MdCustomer;
import org.dromara.erp.domain.MdItem;
import org.dromara.erp.domain.MdWarehouse;
import org.dromara.erp.domain.SoOrder;
import org.dromara.erp.domain.SoOrderItem;
import org.dromara.erp.domain.bo.SoOrderItemBo;
import org.dromara.erp.domain.bo.SoOrderSaveBo;
import org.dromara.erp.domain.enums.SoStatus;
import org.dromara.erp.mapper.MdCustomerMapper;
import org.dromara.erp.mapper.MdItemMapper;
import org.dromara.erp.mapper.MdWarehouseMapper;
import org.dromara.erp.mapper.SoOrderItemMapper;
import org.dromara.erp.mapper.SoOrderMapper;
import org.dromara.erp.mapper.SoShipmentMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Date;
import java.util.List;

/**
 * 销售订单服务
 *
 * <p>与采购单的关键差异：<b>审核即占用库存</b>。</p>
 * <pre>
 *   审核  → 逐行 reserve()，locked_qty 增加
 *   出库  → 由 SalesShipmentService 调 shipOut() 释放并扣减
 *   关闭  → 释放未发部分的锁定
 * </pre>
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class SalesOrderService {

    private static final int SCALE = 4;

    private final SoOrderMapper orderMapper;
    private final SoOrderItemMapper orderItemMapper;
    private final SoShipmentMapper shipmentMapper;
    private final MdCustomerMapper customerMapper;
    private final MdItemMapper mdItemMapper;
    private final MdWarehouseMapper warehouseMapper;
    private final InvStockService invStockService;
    private final ErpNoGenerator noGenerator;

    /**
     * 创建销售订单（草稿）。此时不占库存。
     */
    @Transactional(rollbackFor = Exception.class)
    public Long create(SoOrderSaveBo bo) {
        MdCustomer customer = customerMapper.selectById(bo.getCustomerId());
        if (customer == null) {
            throw new ServiceException("客户不存在");
        }
        if ("1".equals(customer.getStatus())) {
            throw new ServiceException("客户已停用：" + customer.getCustomerName());
        }
        MdWarehouse warehouse = warehouseMapper.selectById(bo.getWarehouseId());
        if (warehouse == null) {
            throw new ServiceException("发货仓库不存在");
        }

        BigDecimal totalQty = BigDecimal.ZERO;
        BigDecimal totalAmount = BigDecimal.ZERO;
        for (SoOrderItemBo it : bo.getItems()) {
            MdItem item = mdItemMapper.selectById(it.getItemId());
            if (item == null) {
                throw new ServiceException("物料不存在：" + it.getItemId());
            }
            totalQty = totalQty.add(it.getQty());
            totalAmount = totalAmount.add(lineAmount(it.getQty(), it.getPrice()));
        }

        // M2-06：外币订单必须显式录入有效汇率，CNY 才允许缺省按 1 处理
        BigDecimal rate = ErpRateRule.resolve(bo.getCurrency(), customer.getCurrency(), bo.getExchangeRate());
        SoOrder order = new SoOrder();
        order.setOrderNo(noGenerator.salesOrderNo());
        order.setCustomerId(bo.getCustomerId());
        order.setWarehouseId(bo.getWarehouseId());
        order.setOrderDate(bo.getOrderDate());
        order.setExpectDate(bo.getExpectDate());
        order.setPlatformOrderNo(bo.getPlatformOrderNo());
        order.setStatus(SoStatus.DRAFT.getCode());
        order.setTotalQty(totalQty);
        order.setTotalAmount(totalAmount);
        order.setCurrency(StringUtils.isBlank(bo.getCurrency()) ? customer.getCurrency() : bo.getCurrency());
        order.setExchangeRate(rate);
        order.setAmountBase(totalAmount.multiply(rate).setScale(SCALE, RoundingMode.HALF_UP));
        order.setRemark(bo.getRemark());
        orderMapper.insert(order);

        int lineNo = 1;
        for (SoOrderItemBo it : bo.getItems()) {
            SoOrderItem item = new SoOrderItem();
            item.setOrderId(order.getId());
            item.setLineNo(lineNo++);
            item.setItemId(it.getItemId());
            item.setQty(it.getQty());
            item.setPrice(it.getPrice());
            item.setAmount(lineAmount(it.getQty(), it.getPrice()));
            item.setShippedQty(BigDecimal.ZERO);
            orderItemMapper.insert(item);
        }
        return order.getId();
    }

    /**
     * 事务四：销售订单审核（0 草稿 → 1 已审核），逐行锁定库存。
     */
    @Transactional(rollbackFor = Exception.class)
    public void audit(Long id) {
        SoOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw new ServiceException("销售订单不存在");
        }
        if (!SoStatus.editable(order.getStatus())) {
            throw new ServiceException("只有草稿状态的订单可以审核，当前状态：" + SoStatus.labelOf(order.getStatus()));
        }
        List<SoOrderItem> items = orderItemMapper.selectByOrderId(id);
        if (items.isEmpty()) {
            throw new ServiceException("订单没有明细，不能审核");
        }
        Long userId = LoginHelper.getUserId();
        for (SoOrderItem it : items) {
            if (it.getQty() == null || it.getQty().signum() <= 0) {
                throw new ServiceException("第 " + it.getLineNo() + " 行数量必须大于 0");
            }
            invStockService.reserve(it.getItemId(), order.getWarehouseId(), it.getQty(),
                order.getOrderNo(), userId);
        }
        order.setStatus(SoStatus.AUDITED.getCode());
        order.setAuditorId(userId);
        order.setAuditTime(new Date());
        orderMapper.updateById(order);
    }

    /**
     * 事务六：销售订单关闭——释放未发部分的锁定。
     */
    @Transactional(rollbackFor = Exception.class)
    public void close(Long id) {
        SoOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw new ServiceException("销售订单不存在");
        }
        if (SoStatus.CLOSED.getCode().equals(order.getStatus())) {
            throw new ServiceException("订单已关闭");
        }
        if (shipmentMapper.countDraftByOrderId(id) > 0) {
            throw new ServiceException("存在未过账的出库单，不能关闭订单");
        }

        // 只有审核过（占过库存）的订单才需要释放
        if (!SoStatus.DRAFT.getCode().equals(order.getStatus())) {
            Long userId = LoginHelper.getUserId();
            for (SoOrderItem it : orderItemMapper.selectByOrderId(id)) {
                BigDecimal remain = nz(it.getQty()).subtract(nz(it.getShippedQty()));
                if (remain.signum() > 0) {
                    invStockService.release(it.getItemId(), order.getWarehouseId(), remain,
                        order.getOrderNo(), userId);
                }
            }
        }

        order.setStatus(SoStatus.CLOSED.getCode());
        order.setCloseTime(new Date());
        orderMapper.updateById(order);
    }

    /**
     * 按发货进度刷新订单状态（由出库过账调用，必须同一事务）。
     */
    @Transactional(rollbackFor = Exception.class)
    public void refreshStatus(Long orderId) {
        SoOrder order = orderMapper.selectById(orderId);
        if (order == null || SoStatus.CLOSED.getCode().equals(order.getStatus())) {
            return;
        }
        BigDecimal total = BigDecimal.ZERO;
        BigDecimal shipped = BigDecimal.ZERO;
        for (SoOrderItem it : orderItemMapper.selectByOrderId(orderId)) {
            total = total.add(nz(it.getQty()));
            shipped = shipped.add(nz(it.getShippedQty()));
        }
        String status;
        if (shipped.signum() <= 0) {
            status = SoStatus.AUDITED.getCode();
        } else if (shipped.compareTo(total) < 0) {
            status = SoStatus.PARTIAL.getCode();
        } else {
            status = SoStatus.DONE.getCode();
        }
        order.setStatus(status);
        orderMapper.updateById(order);
    }

    /**
     * 分页查询（按创建部门 / 创建人做数据权限过滤）
     */
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public PageResult<SoOrder> queryPage(String orderNo, Long customerId, String status, PageQuery pageQuery) {
        LambdaQueryWrapper<SoOrder> lqw = Wrappers.lambdaQuery();
        lqw.like(StringUtils.isNotBlank(orderNo), SoOrder::getOrderNo, orderNo);
        lqw.eq(customerId != null, SoOrder::getCustomerId, customerId);
        lqw.eq(StringUtils.isNotBlank(status), SoOrder::getStatus, status);
        lqw.orderByDesc(SoOrder::getCreateTime);
        Page<SoOrder> page = orderMapper.selectPage(pageQuery.build(), lqw);
        return PageResult.build(page.getRecords(), page.getTotal());
    }

    /**
     * 订单明细（带可见性校验）
     */
    public List<SoOrderItem> queryItems(Long orderId) {
        if (orderMapper.selectById(orderId) == null) {
            throw new ServiceException("无权查看该销售订单");
        }
        return orderItemMapper.selectByOrderId(orderId);
    }

    private static BigDecimal lineAmount(BigDecimal qty, BigDecimal price) {
        return qty.multiply(price).setScale(SCALE, RoundingMode.HALF_UP);
    }

    private static BigDecimal nz(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }
}
