package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.PoOrderItem;

import java.math.BigDecimal;
import java.util.List;

/**
 * 采购订单明细 Mapper
 *
 * @author erp
 */
public interface PoOrderItemMapper extends BaseMapperPlus<PoOrderItem, PoOrderItem> {

    @Select("select * from po_order_item where order_id = #{orderId} order by line_no")
    List<PoOrderItem> selectByOrderId(@Param("orderId") Long orderId);

    @Select("select * from po_order_item where id = #{id} for update")
    PoOrderItem selectByIdForUpdate(@Param("id") Long id);

    /**
     * 累加已入库数量（在数据库端自增，避免读改写丢失更新）
     */
    @Update("update po_order_item set received_qty = received_qty + #{delta}, update_time = sysdate() where id = #{id}")
    int addReceivedQty(@Param("id") Long id, @Param("delta") BigDecimal delta);
}
