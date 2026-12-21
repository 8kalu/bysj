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
import org.dromara.erp.domain.SoOrder;
import org.dromara.erp.domain.SoOrderItem;
import org.dromara.erp.domain.SoShipment;
import org.dromara.erp.domain.SoShipmentItem;
import org.dromara.erp.domain.bo.SoShipmentItemBo;
import org.dromara.erp.domain.bo.SoShipmentSaveBo;
import org.dromara.erp.domain.bo.UnorderedDocItemBo;
import org.dromara.erp.domain.bo.UnorderedShipmentBo;
import org.dromara.erp.domain.enums.ShipmentStatus;
import org.dromara.erp.domain.enums.StockBizType;
import org.dromara.erp.domain.enums.SoStatus;
import org.dromara.erp.mapper.MdItemMapper;
import org.dromara.erp.mapper.MdWarehouseMapper;
import org.dromara.erp.mapper.SoOrderItemMapper;
import org.dromara.erp.mapper.SoOrderMapper;
import org.dromara.erp.mapper.SoShipmentItemMapper;
import org.dromara.erp.mapper.SoShipmentMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 销售出库服务
 *
 * <p>核心是 {@link #post}：出库过账要在同一事务里完成四件事——
 * 释放锁定、扣减物理库存、回写已发数量、刷新订单状态。
 * 少任何一步都会导致「账实不符」或「锁定泄漏」。</p>
 *
 * <p>M2-04：{@code orderId == null} 的无单出库走 {@link #createUnordered} +
 * {@link #postUnordered}，只扣库存，不释放锁定、不碰订单表。</p>
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class SalesShipmentService {

    private final SoShipmentMapper shipmentMapper;
    private final SoShipmentItemMapper shipmentItemMapper;
    private final SoOrderMapper orderMapper;
    private final SoOrderItemMapper orderItemMapper;
    private final MdWarehouseMapper warehouseMapper;
    private final MdItemMapper itemMapper;
    private final InvStockService invStockService;
    private final SalesOrderService salesOrderService;
    private final ErpNoGenerator noGenerator;

    /**
     * 创建无单出库单（草稿，M2-04 方案 B 独立入口）。
     *
     * <p>不查订单、不校验仓库与订单一致、不预占库存；明细 {@code order_item_id} 留空，
     * {@code should_qty = real_qty}。</p>
     */
    @Transactional(rollbackFor = Exception.class)
    public Long createUnordered(UnorderedShipmentBo bo) {
        MdWarehouse warehouse = warehouseMapper.selectById(bo.getWarehouseId());
        if (warehouse == null) {
            throw new ServiceException("仓库不存在");
        }
        Map<Long, BigDecimal> merged = mergeUnorderedItems(bo.getItems());

        SoShipment shipment = new SoShipment();
        shipment.setShipmentNo(noGenerator.shipmentNo());
        shipment.setWarehouseId(bo.getWarehouseId());
        shipment.setShipmentDate(bo.getShipmentDate());
        shipment.setStatus(ShipmentStatus.DRAFT.getCode());
        shipment.setOperatorId(LoginHelper.getUserId());
        shipment.setRemark(bo.getRemark());
        shipmentMapper.insert(shipment);

        for (Map.Entry<Long, BigDecimal> e : merged.entrySet()) {
            SoShipmentItem item = new SoShipmentItem();
            item.setShipmentId(shipment.getId());
            item.setItemId(e.getKey());
            item.setShouldQty(e.getValue());
            item.setRealQty(e.getValue());
            shipmentItemMapper.insert(item);
        }
        return shipment.getId();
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
     * 创建出库单（草稿），此时不动库存、不释放锁定。
     */
    @Transactional(rollbackFor = Exception.class)
    public Long create(SoShipmentSaveBo bo) {
        SoOrder order = orderMapper.selectById(bo.getOrderId());
        if (order == null) {
            throw new ServiceException("销售订单不存在");
        }
        if (!SoStatus.shippable(order.getStatus())) {
            throw new ServiceException("订单当前状态不允许出库：" + order.getOrderNo());
        }
        // 预留是在「订单发货仓」上锁的，出库也必须从同一个仓发，否则释放不到
        if (!bo.getWarehouseId().equals(order.getWarehouseId())) {
            throw new ServiceException("发货仓库必须与订单的发货仓一致");
        }
        MdWarehouse warehouse = warehouseMapper.selectById(bo.getWarehouseId());
        if (warehouse == null) {
            throw new ServiceException("仓库不存在");
        }

        SoShipment shipment = new SoShipment();
        shipment.setShipmentNo(noGenerator.shipmentNo());
        shipment.setOrderId(bo.getOrderId());
        shipment.setWarehouseId(bo.getWarehouseId());
        shipment.setShipmentDate(bo.getShipmentDate());
        shipment.setStatus(ShipmentStatus.DRAFT.getCode());
        shipment.setTrackingNo(bo.getTrackingNo());
        shipment.setLogisticsChannel(bo.getLogisticsChannel());
        shipment.setOperatorId(LoginHelper.getUserId());
        shipment.setRemark(bo.getRemark());
        shipmentMapper.insert(shipment);

        for (SoShipmentItemBo it : bo.getItems()) {
            SoOrderItem orderItem = orderItemMapper.selectById(it.getOrderItemId());
            if (orderItem == null || !orderItem.getOrderId().equals(order.getId())) {
                throw new ServiceException("出库明细与订单不匹配：" + it.getOrderItemId());
            }
            BigDecimal remain = remainOf(orderItem);
            if (it.getRealQty().compareTo(remain) > 0) {
                throw new ServiceException("物料 " + orderItem.getItemId()
                    + " 实发数量超过待发数量（剩余 " + remain + "）");
            }
            SoShipmentItem item = new SoShipmentItem();
            item.setShipmentId(shipment.getId());
            item.setOrderItemId(orderItem.getId());
            item.setItemId(orderItem.getItemId());
            item.setShouldQty(remain);
            item.setRealQty(it.getRealQty());
            item.setDiffReason(it.getDiffReason());
            shipmentItemMapper.insert(item);
        }
        return shipment.getId();
    }

    /**
     * 事务五：出库过账。
     *
     * <pre>
     *   释放锁定 → 扣物理库存 → 已发数量累加 → 刷新订单状态 → 出库单置已过账
     * </pre>
     *
     * <p>M2-04：无单单在最前面早返回，原有按单代码路径一字未改。</p>
     */
    @Transactional(rollbackFor = Exception.class)
    public void post(Long shipmentId) {
        SoShipment shipment = shipmentMapper.selectById(shipmentId);
        if (shipment == null) {
            throw new ServiceException("出库单不存在");
        }
        if (shipment.getOrderId() == null) {
            postUnordered(shipmentId, shipment);
            return;
        }
        if (ShipmentStatus.isPosted(shipment.getStatus())) {
            throw new ServiceException("出库单已过账，不能重复过账");
        }
        // 数据权限校验：看不到该订单就不允许过账
        if (orderMapper.selectById(shipment.getOrderId()) == null) {
            throw new ServiceException("无权操作该销售订单");
        }

        SoOrder order = orderMapper.selectByIdForUpdate(shipment.getOrderId());
        if (order == null) {
            throw new ServiceException("销售订单不存在");
        }
        if (!SoStatus.shippable(order.getStatus())) {
            throw new ServiceException("订单当前状态不允许出库：" + order.getOrderNo());
        }

        List<SoShipmentItem> items = shipmentItemMapper.selectByShipmentId(shipmentId);
        if (items.isEmpty()) {
            throw new ServiceException("出库单没有明细，不能过账");
        }

        Long operatorId = LoginHelper.getUserId();
        for (SoShipmentItem it : items) {
            SoOrderItem orderItem = orderItemMapper.selectByIdForUpdate(it.getOrderItemId());
            if (orderItem == null || !orderItem.getOrderId().equals(order.getId())) {
                throw new ServiceException("出库明细与订单不匹配：" + it.getOrderItemId());
            }
            BigDecimal realQty = nz(it.getRealQty());
            if (realQty.signum() <= 0) {
                throw new ServiceException("实发数量必须大于 0");
            }
            BigDecimal remain = remainOf(orderItem);
            if (realQty.compareTo(remain) > 0) {
                throw new ServiceException("物料 " + orderItem.getItemId()
                    + " 实发数量超过待发数量（剩余 " + remain + "）");
            }

            // 1) 释放锁定 + 扣物理库存（同一事务，内部加行锁）
            invStockService.shipOut(orderItem.getItemId(), shipment.getWarehouseId(),
                realQty, shipment.getShipmentNo(), operatorId);

            // 2) 订单明细累加已发数量
            orderItemMapper.addShippedQty(orderItem.getId(), realQty);
        }

        // 3) 刷新订单状态（部分发货 / 全部发货）
        salesOrderService.refreshStatus(order.getId());

        // 4) 出库单置为已过账
        shipment.setStatus(ShipmentStatus.POSTED.getCode());
        shipment.setPostTime(new Date());
        shipmentMapper.updateById(shipment);
    }

    /**
     * 无单出库过账（M2-04）：只扣库存 + 写流水，**不调用** {@code shipOut()}。
     *
     * <p>{@code shipOut()} 会释放销售订单预留的 {@code locked_qty}，无单没有订单可释放；
     * 直接走 {@code change(-qty)}，其内部 {@code after >= lockedQty} 保证不吃掉已锁定量。</p>
     */
    private void postUnordered(Long shipmentId, SoShipment shipment) {
        SoShipment locked = shipmentMapper.selectByIdForUpdate(shipmentId);
        if (locked == null || !ShipmentStatus.DRAFT.getCode().equals(locked.getStatus())) {
            throw new ServiceException("出库单已过账或已红冲，不能重复过账");
        }
        List<SoShipmentItem> items = shipmentItemMapper.selectByShipmentId(shipmentId);
        if (items.isEmpty()) {
            throw new ServiceException("出库单没有明细，不能过账");
        }
        Long operatorId = LoginHelper.getUserId();
        for (SoShipmentItem it : items) {
            BigDecimal qty = nz(it.getRealQty());
            if (qty.signum() <= 0) {
                throw new ServiceException("实发数量必须大于 0");
            }
            invStockService.change(it.getItemId(), shipment.getWarehouseId(), null,
                StockBizType.SALE_OUT, shipment.getShipmentNo(), qty.negate(), operatorId);
        }
        shipment.setStatus(ShipmentStatus.POSTED.getCode());
        shipment.setPostTime(new Date());
        shipmentMapper.updateById(shipment);
    }

    /**
     * 分页查询（按创建部门 / 创建人做数据权限过滤）
     */
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public PageResult<SoShipment> queryPage(String shipmentNo, Long orderId, String status, PageQuery pageQuery) {
        LambdaQueryWrapper<SoShipment> lqw = Wrappers.lambdaQuery();
        lqw.like(StringUtils.isNotBlank(shipmentNo), SoShipment::getShipmentNo, shipmentNo);
        lqw.eq(orderId != null, SoShipment::getOrderId, orderId);
        lqw.eq(StringUtils.isNotBlank(status), SoShipment::getStatus, status);
        lqw.orderByDesc(SoShipment::getCreateTime);
        Page<SoShipment> page = shipmentMapper.selectPage(pageQuery.build(), lqw);
        return PageResult.build(page.getRecords(), page.getTotal());
    }

    /**
     * 出库单明细（带可见性校验）
     */
    public List<SoShipmentItem> queryItems(Long shipmentId) {
        if (shipmentMapper.selectById(shipmentId) == null) {
            throw new ServiceException("无权查看该出库单");
        }
        return shipmentItemMapper.selectByShipmentId(shipmentId);
    }

    private static BigDecimal remainOf(SoOrderItem item) {
        return nz(item.getQty()).subtract(nz(item.getShippedQty()));
    }

    private static BigDecimal nz(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }

    /**
     * 红冲出库单：加回库存（不重新锁定）→ 回退订单行 → 刷新订单状态 → 原单置已红冲。
     */
    @Transactional(rollbackFor = Exception.class)
    public void reverse(Long shipmentId, String reason, String reverseType) {
        SoShipment shipment = shipmentMapper.selectById(shipmentId);
        if (shipment == null) {
            throw new ServiceException("出库单不存在或无权操作");
        }
        if (!ShipmentStatus.POSTED.getCode().equals(shipment.getStatus())) {
            if (ShipmentStatus.REVERSED.getCode().equals(shipment.getStatus())) {
                throw new ServiceException("该出库单已红冲，不能重复红冲");
            }
            throw new ServiceException("只有已过账的出库单才能红冲");
        }
        if (reason == null || reason.trim().isEmpty()) {
            throw new ServiceException("请填写红冲原因");
        }
        if (!"MISTAKE".equals(reverseType) && !"RETURN".equals(reverseType)) {
            throw new ServiceException("请选择红冲类型：MISTAKE 纠正错误 / RETURN 客户退货");
        }
        Long operatorId = LoginHelper.getUserId();
        List<SoShipmentItem> items = shipmentItemMapper.selectByShipmentId(shipmentId);
        for (SoShipmentItem it : items) {
            BigDecimal realQty = it.getRealQty() == null ? BigDecimal.ZERO : it.getRealQty();
            if (realQty.signum() <= 0) {
                continue;
            }
            invStockService.change(it.getItemId(), shipment.getWarehouseId(), null,
                StockBizType.SALE_REVERSE, shipment.getShipmentNo(), realQty, operatorId, null);
            if (shipment.getOrderId() != null && it.getOrderItemId() != null) {
                orderItemMapper.addShippedQty(it.getOrderItemId(), realQty.negate());
            }
        }
        if (shipment.getOrderId() != null) {
            salesOrderService.refreshStatus(shipment.getOrderId());
        }
        shipment.setStatus(ShipmentStatus.REVERSED.getCode());
        shipment.setReverseTime(new java.util.Date());
        shipment.setReverseBy(operatorId);
        shipment.setReverseReason(reason.trim());
        shipment.setReverseType(reverseType);
        shipmentMapper.updateById(shipment);
    }
}
