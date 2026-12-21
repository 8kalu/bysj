package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.erp.domain.vo.export.PoLineExportVo;
import org.dromara.erp.domain.vo.export.ReceiptLineExportVo;
import org.dromara.erp.domain.vo.export.ShipmentLineExportVo;
import org.dromara.erp.domain.vo.export.SoLineExportVo;

import java.util.List;

/**
 * 单据明细导出查询（一行 = 一条明细）。
 *
 * <p>直接用 join 把名称、状态文案、金额算好，导出文件拿到就能用，
 * 不用前端再翻译一次，也避免导出与页面口径不一致。</p>
 *
 * @author erp
 */
@Mapper
public interface ErpExportMapper {

    @Select("""
        <script>
        select o.order_no as orderNo, date_format(o.order_date, '%Y-%m-%d') as orderDate,
               s.supplier_name as supplierName,
               o.currency as currency,
               case o.status when '0' then '草稿' when '1' then '已审核'
                    when '2' then '部分入库' when '3' then '全部入库' else '已关闭' end as statusText,
               m.item_code as itemCode, m.item_name as itemName, m.spec as spec, m.unit as unit,
               i.qty as qty, i.price as price, round(i.qty * i.price, 2) as amount,
               i.received_qty as receivedQty
        from po_order_item i
        join po_order o on o.id = i.order_id
        left join md_supplier s on s.id = o.supplier_id
        left join md_item m on m.id = i.item_id
        where o.del_flag = '0'
          <if test="orderNo != null and orderNo != ''"> and o.order_no like concat('%', #{orderNo}, '%')</if>
          <if test="status != null and status != ''"> and o.status = #{status}</if>
        order by o.order_no, i.id
        </script>
        """)
    List<PoLineExportVo> exportPoLines(@Param("orderNo") String orderNo, @Param("status") String status);

    @Select("""
        <script>
        select r.receipt_no as receiptNo, date_format(r.receipt_date, '%Y-%m-%d') as receiptDate,
               ifnull(o.order_no, '无单') as orderNo, s.supplier_name as supplierName, w.warehouse_name as warehouseName,
               case r.status when '0' then '草稿' when '1' then '已过账' when '2' then '已红冲' else r.status end as statusText,
               m.item_code as itemCode, m.item_name as itemName, m.spec as spec, m.unit as unit,
               ri.should_qty as shouldQty, ri.real_qty as realQty, ri.diff_reason as diffReason
        from po_receipt_item ri
        join po_receipt r on r.id = ri.receipt_id
        left join po_order o on o.id = r.order_id
        left join md_supplier s on s.id = o.supplier_id
        left join md_warehouse w on w.id = r.warehouse_id
        left join md_item m on m.id = ri.item_id
        where r.del_flag = '0'
          <if test="receiptNo != null and receiptNo != ''"> and r.receipt_no like concat('%', #{receiptNo}, '%')</if>
          <if test="status != null and status != ''"> and r.status = #{status}</if>
        order by r.receipt_no, ri.id
        </script>
        """)
    List<ReceiptLineExportVo> exportReceiptLines(@Param("receiptNo") String receiptNo, @Param("status") String status);

    @Select("""
        <script>
        select o.order_no as orderNo, date_format(o.order_date, '%Y-%m-%d') as orderDate,
               c.customer_name as customerName, w.warehouse_name as warehouseName,
               o.currency as currency,
               case o.status when '0' then '草稿' when '1' then '已审核'
                    when '2' then '部分发货' when '3' then '全部发货' else '已关闭' end as statusText,
               m.item_code as itemCode, m.item_name as itemName, m.spec as spec, m.unit as unit,
               i.qty as qty, i.price as price, round(i.qty * i.price, 2) as amount,
               i.shipped_qty as shippedQty
        from so_order_item i
        join so_order o on o.id = i.order_id
        left join md_customer c on c.id = o.customer_id
        left join md_warehouse w on w.id = o.warehouse_id
        left join md_item m on m.id = i.item_id
        where o.del_flag = '0'
          <if test="orderNo != null and orderNo != ''"> and o.order_no like concat('%', #{orderNo}, '%')</if>
          <if test="status != null and status != ''"> and o.status = #{status}</if>
        order by o.order_no, i.id
        </script>
        """)
    List<SoLineExportVo> exportSoLines(@Param("orderNo") String orderNo, @Param("status") String status);

    @Select("""
        <script>
        select sh.shipment_no as shipmentNo, date_format(sh.shipment_date, '%Y-%m-%d') as shipmentDate,
               ifnull(o.order_no, '无单') as orderNo, c.customer_name as customerName, w.warehouse_name as warehouseName,
               case sh.status when '0' then '草稿' when '1' then '已过账' when '2' then '已红冲' else sh.status end as statusText,
               sh.logistics_channel as logisticsChannel, sh.tracking_no as trackingNo,
               m.item_code as itemCode, m.item_name as itemName, m.spec as spec, m.unit as unit,
               si.should_qty as shouldQty, si.real_qty as realQty, si.diff_reason as diffReason
        from so_shipment_item si
        join so_shipment sh on sh.id = si.shipment_id
        left join so_order o on o.id = sh.order_id
        left join md_customer c on c.id = o.customer_id
        left join md_warehouse w on w.id = sh.warehouse_id
        left join md_item m on m.id = si.item_id
        where sh.del_flag = '0'
          <if test="shipmentNo != null and shipmentNo != ''"> and sh.shipment_no like concat('%', #{shipmentNo}, '%')</if>
          <if test="status != null and status != ''"> and sh.status = #{status}</if>
        order by sh.shipment_no, si.id
        </script>
        """)
    List<ShipmentLineExportVo> exportShipmentLines(@Param("shipmentNo") String shipmentNo,
                                                   @Param("status") String status);
}
