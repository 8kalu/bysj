package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.SoOrder;

import java.io.Serializable;

/**
 * 销售订单 Mapper
 *
 * <p>与采购单一致：{@code selectById} 带数据权限，{@code selectByIdForUpdate} 不带
 * （用于事务内并发控制，调用前必须已做可见性校验）。</p>
 *
 * @author erp
 */
public interface SoOrderMapper extends BaseMapperPlus<SoOrder, SoOrder> {

    @Override
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    SoOrder selectById(@Param("id") Serializable id);

    @Select("select * from so_order where id = #{id} and del_flag = '0' for update")
    SoOrder selectByIdForUpdate(@Param("id") Long id);
}
