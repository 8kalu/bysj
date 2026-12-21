package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.InvStock;

/**
 * 库存 Mapper
 *
 * @author erp
 */
public interface InvStockMapper extends BaseMapperPlus<InvStock, InvStock> {

    /**
     * 加行锁读取库存记录，用于并发场景下的安全扣减。
     *
     * @return 不存在时返回 null
     */
    @Select("""
        select * from inv_stock
        where item_id = #{itemId} and warehouse_id = #{warehouseId} and batch_no = #{batchNo}
        for update
        """)
    InvStock selectForUpdate(@Param("itemId") Long itemId,
                             @Param("warehouseId") Long warehouseId,
                             @Param("batchNo") String batchNo);

    /**
     * 库存余额与流水汇总是否一致（对账用），返回不一致的记录数
     */
    @Select("""
        select count(1) from (
            select s.id
            from inv_stock s
            left join (
                select item_id, warehouse_id, batch_no, sum(change_qty) as total
                from inv_stock_log group by item_id, warehouse_id, batch_no
            ) l on l.item_id = s.item_id and l.warehouse_id = s.warehouse_id and l.batch_no = s.batch_no
            where s.qty <> ifnull(l.total, 0)
        ) t
        """)
    int countMismatch();
}
