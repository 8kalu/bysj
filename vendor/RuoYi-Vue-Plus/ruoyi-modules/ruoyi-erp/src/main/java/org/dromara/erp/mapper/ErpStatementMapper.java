package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.erp.domain.vo.StatementLineVo;

import java.util.List;

/**
 * 供应商对账单聚合查询（只读，不进事务）。
 *
 * <p>口径见 docs/sdd/specs/M2-01-供应商对账单/spec.md：
 * 按入库单统计，inner join 采购订单天然排除无单入库单（FR-13）；
 * 金额取订单行单价而非物料当前标准价，避免历史金额漂移。</p>
 *
 * @author erp
 */
@Mapper
public interface ErpStatementMapper {

    @Select("""
        <script>
        select r.id as receiptId, r.receipt_no as receiptNo,
               date_format(r.receipt_date, '%Y-%m-%d') as receiptDate,
               r.status as status, r.reverse_type as reverseType,
               date_format(r.reverse_time, '%Y-%m-%d %H:%i') as reverseTime,
               o.id as orderId, o.order_no as orderNo,
               s.id as supplierId, s.supplier_name as supplierName,
               o.currency as currency, o.exchange_rate as exchangeRate,
               sum(ri.real_qty * oi.price) as amount,
               sum(ri.real_qty * oi.price) * o.exchange_rate as amountBase,
               count(ri.id) as lineCount
        from po_receipt r
        join po_order o on o.id = r.order_id and o.del_flag = '0'
        join md_supplier s on s.id = o.supplier_id
        join po_receipt_item ri on ri.receipt_id = r.id
        join po_order_item oi on oi.id = ri.order_item_id
        where r.del_flag = '0' and r.status in ('1','2')
          and date_format(r.receipt_date, '%Y-%m') = #{month}
          <if test='supplierId != null'> and s.id = #{supplierId} </if>
        group by r.id, r.receipt_no, r.receipt_date, r.status, r.reverse_type, r.reverse_time,
                 o.id, o.order_no, s.id, s.supplier_name, o.currency, o.exchange_rate
        order by s.supplier_name, r.receipt_date, r.receipt_no
        </script>
        """)
    List<StatementLineVo> statementLines(@Param("month") String month,
                                         @Param("supplierId") Long supplierId);
}
