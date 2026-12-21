package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.erp.domain.vo.StockAlertVo;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

/**
 * 首页看板聚合查询。
 *
 * <p>都是只读统计，不参与业务事务，所以直接用注解 SQL，不进 Service 事务。</p>
 *
 * @author erp
 */
@Mapper
public interface ErpDashboardMapper {

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    @Select("select status, count(1) as cnt from po_order where del_flag = '0' group by status")
    List<Map<String, Object>> poStatusCount();

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    @Select("select status, count(1) as cnt from so_order where del_flag = '0' group by status")
    List<Map<String, Object>> soStatusCount();

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    @Select("select count(1) from po_receipt where del_flag = '0' and status = '0'")
    Long receiptDraft();

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    @Select("select count(1) from so_shipment where del_flag = '0' and status = '0'")
    Long shipmentDraft();

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    @Select("select ifnull(sum(amount_base), 0) from po_order "
        + "where del_flag = '0' and status in ('1','2','3') "
        + "and order_date >= date_format(curdate(), '%Y-%m-01') "
        + "and order_date < date_add(date_format(curdate(), '%Y-%m-01'), interval 1 month)")
    BigDecimal poMonthAmount();

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    @Select("select ifnull(sum(amount_base), 0) from so_order "
        + "where del_flag = '0' and status in ('1','2','3') "
        + "and order_date >= date_format(curdate(), '%Y-%m-01') "
        + "and order_date < date_add(date_format(curdate(), '%Y-%m-01'), interval 1 month)")
    BigDecimal soMonthAmount();

    /**
     * 超期未收满：订单已审核且有明细未收完，且已过交期。
     * 按明细行计数（一张单可能多行超期）。
     */
    @DataPermission({
        @DataColumn(key = "deptName", value = "o.create_dept"),
        @DataColumn(key = "userName", value = "o.create_by")
    })
    @Select("select count(1) from po_order_item i join po_order o on o.id = i.order_id "
        + "where o.del_flag = '0' and o.status in ('1','2') "
        + "and o.expect_date is not null and o.expect_date < curdate() "
        + "and i.received_qty < i.qty")
    Long overdueReceiptLines();

    /** 可用量 <= 安全库存的物料行数（inv_stock 没有 del_flag，别加） */
    @Select("select count(1) from inv_stock s join md_item m on m.id = s.item_id "
        + "where m.del_flag = '0' and (s.qty - s.locked_qty) <= m.safety_stock")
    Long stockAlertCount();

    /** 库存预警明细：可用量低于安全库存的物料 + 缺口 */
    @Select("select m.id as itemId, m.item_code as itemCode, m.item_name as itemName, "
        + "m.spec as spec, m.unit as unit, s.warehouse_id as warehouseId, w.warehouse_name as warehouseName, "
        + "s.qty as qty, s.locked_qty as lockedQty, (s.qty - s.locked_qty) as availableQty, "
        + "m.safety_stock as safetyStock, (m.safety_stock - (s.qty - s.locked_qty)) as shortage "
        + "from inv_stock s "
        + "join md_item m on m.id = s.item_id "
        + "left join md_warehouse w on w.id = s.warehouse_id "
        + "where m.del_flag = '0' and (s.qty - s.locked_qty) <= m.safety_stock "
        + "order by (m.safety_stock - (s.qty - s.locked_qty)) desc")
    List<StockAlertVo> stockAlerts();

    /** 库存总金额（按标准成本估算） */
    @Select("select ifnull(sum(s.qty * m.standard_price), 0) from inv_stock s "
        + "join md_item m on m.id = s.item_id where m.del_flag = '0'")
    BigDecimal stockAmount();

    @DataPermission({
        @DataColumn(key = "deptName", value = "o.create_dept"),
        @DataColumn(key = "userName", value = "o.create_by")
    })
    @Select("select o.id, o.order_no as orderNo, s.supplier_name as supplierName, "
        + "o.total_amount as totalAmount, o.currency, o.status, o.order_date as orderDate, o.expect_date as expectDate "
        + "from po_order o left join md_supplier s on s.id = o.supplier_id "
        + "where o.del_flag = '0' order by o.create_time desc, o.id desc limit 5")
    List<Map<String, Object>> recentPo();

    @DataPermission({
        @DataColumn(key = "deptName", value = "o.create_dept"),
        @DataColumn(key = "userName", value = "o.create_by")
    })
    @Select("select o.id, o.order_no as orderNo, c.customer_name as customerName, "
        + "o.total_amount as totalAmount, o.currency, o.status, o.order_date as orderDate "
        + "from so_order o left join md_customer c on c.id = o.customer_id "
        + "where o.del_flag = '0' order by o.create_time desc, o.id desc limit 5")
    List<Map<String, Object>> recentSo();
}
