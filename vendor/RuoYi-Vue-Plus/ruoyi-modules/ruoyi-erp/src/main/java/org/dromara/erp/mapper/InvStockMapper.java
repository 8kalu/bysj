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

    /** 同时核对实物与锁定库存，流水记录缺失余额也计入差异。 */
    @Select("""
        with ledger as (
            select item_id, warehouse_id, batch_no,
                   sum(change_qty) as qty, sum(change_locked) as locked_qty
            from inv_stock_log
            group by item_id, warehouse_id, batch_no
        ), stock_keys as (
            select item_id, warehouse_id, batch_no from inv_stock
            union
            select item_id, warehouse_id, batch_no from ledger
        )
        select count(*)
        from stock_keys k
        left join inv_stock s
          on s.item_id = k.item_id and s.warehouse_id = k.warehouse_id and s.batch_no <=> k.batch_no
        left join ledger l
          on l.item_id = k.item_id and l.warehouse_id = k.warehouse_id and l.batch_no <=> k.batch_no
        where s.id is null or s.qty <> coalesce(l.qty, 0) or s.locked_qty <> coalesce(l.locked_qty, 0)
           or s.qty < 0 or s.locked_qty < 0 or s.locked_qty > s.qty
        """)
    int countMismatch();
}
