package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.SoShipment;

import java.io.Serializable;
import java.util.List;

/**
 * 销售出库单 Mapper
 *
 * @author erp
 */
public interface SoShipmentMapper extends BaseMapperPlus<SoShipment, SoShipment> {

    @Override
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    SoShipment selectById(@Param("id") Serializable id);

    /**
     * 事务内按主键加行锁（M2-04 无单过账防并发双扣）。
     * 不加 @DataPermission：调用方必须先用带权限的 selectById 校验可见性。
     */
    @Select("select * from so_shipment where id = #{id} for update")
    SoShipment selectByIdForUpdate(@Param("id") Long id);

    @Select("select * from so_shipment where order_id = #{orderId} and del_flag = '0' order by shipment_date")
    List<SoShipment> selectByOrderId(@Param("orderId") Long orderId);

    @Select("select count(1) from so_shipment where order_id = #{orderId} and status = '0' and del_flag = '0'")
    int countDraftByOrderId(@Param("orderId") Long orderId);
}
