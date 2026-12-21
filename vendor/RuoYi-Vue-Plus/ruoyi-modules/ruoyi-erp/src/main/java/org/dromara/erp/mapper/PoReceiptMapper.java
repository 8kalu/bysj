package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.PoReceipt;

import java.io.Serializable;
import java.util.List;

/**
 * 采购入库单 Mapper
 *
 * @author erp
 */
public interface PoReceiptMapper extends BaseMapperPlus<PoReceipt, PoReceipt> {

    /**
     * 按主键查询（带数据权限）
     */
    @Override
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    PoReceipt selectById(@Param("id") Serializable id);

    /**
     * 事务内按主键加行锁（M2-04 无单过账防并发双扣）。
     * 不加 @DataPermission：调用方必须先用带权限的 selectById 校验可见性。
     */
    @Select("select * from po_receipt where id = #{id} for update")
    PoReceipt selectByIdForUpdate(@Param("id") Long id);

    @Select("select * from po_receipt where order_id = #{orderId} and del_flag = '0' order by receipt_date")
    List<PoReceipt> selectByOrderId(@Param("orderId") Long orderId);

    /**
     * 统计某订单下未过账的入库单数量
     */
    @Select("select count(1) from po_receipt where order_id = #{orderId} and status = '0' and del_flag = '0'")
    int countDraftByOrderId(@Param("orderId") Long orderId);
}
