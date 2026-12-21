package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.PoOrder;
import org.dromara.erp.domain.vo.PurchaseAmountVo;

import java.io.Serializable;
import java.time.LocalDate;

/**
 * 采购订单 Mapper
 *
 * <p>数据权限说明：订单按「创建部门 / 创建人」做行级过滤，
 * 对应 {@code sys_role.data_scope} 的 1~5 五档策略。
 * 加锁查询 {@link #selectByIdForUpdate} 不参与过滤，
 * 因为它用于过账事务内部的并发控制，调用前必须已做可见性校验。</p>
 *
 * @author erp
 */
public interface PoOrderMapper extends BaseMapperPlus<PoOrder, PoOrder> {

    /**
     * 按主键查询（带数据权限）：看不到的订单等同于不存在
     *
     * <p>注意：{@code selectPage} 不能在 Mapper 里重写——
     * 重写后 MyBatis-Plus 不再注入该语句，会报 Invalid bound statement。
     * 分页查询的数据权限改在 Service 方法上声明。</p>
     */
    @Override
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    PoOrder selectById(@Param("id") Serializable id);

    /**
     * 加行锁读取订单，避免并发过账导致状态错乱。
     *
     * <p>此方法<b>不做</b>数据权限过滤，仅供事务内部使用。</p>
     */
    @Select("select * from po_order where id = #{id} and del_flag = '0' for update")
    PoOrder selectByIdForUpdate(@Param("id") Long id);

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    @Select("""
        <script>
        select coalesce(sum(amount_base), 0) as amountBase, count(*) as orderCount
        from po_order
        where del_flag = '0' and status = '1'
        <if test="start != null">
          and order_date &gt;= #{start} and order_date &lt; #{end}
        </if>
        </script>
        """)
    PurchaseAmountVo approvedAmount(@Param("start") LocalDate start, @Param("end") LocalDate end);

}
