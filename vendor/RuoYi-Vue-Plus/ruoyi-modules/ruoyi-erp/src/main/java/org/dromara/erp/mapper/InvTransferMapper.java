package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.InvTransfer;
import org.dromara.erp.domain.vo.export.TransferLineExportVo;

import java.util.List;

/**
 * 库存调拨单 Mapper（M2-05）。
 *
 * @author erp
 */
@Mapper
public interface InvTransferMapper extends BaseMapperPlus<InvTransfer, InvTransfer> {

    /**
     * 加行锁读取调拨单，防止「同一张单并发过账/红冲」双扣。
     * 与 PoOrderMapper#selectByIdForUpdate 同一思路。
     */
    @Select("select * from inv_transfer where id = #{id} and del_flag = '0' for update")
    InvTransfer selectByIdForUpdate(@Param("id") Long id);

    /**
     * 调拨明细导出：一行一条明细，仓库/物料名称在 SQL 里 join 好，
     * 保证导出文件与页面看到的口径一致。
     */
    @Select("""
        <script>
        select t.transfer_no as transferNo,
               date_format(t.transfer_date, '%Y-%m-%d') as transferDate,
               wf.warehouse_name as fromWarehouseName,
               wt.warehouse_name as toWarehouseName,
               m.item_code as itemCode, m.item_name as itemName,
               i.qty as qty,
               case t.status when '0' then '草稿' when '1' then '已过账' when '2' then '已红冲'
                    else t.status end as statusText,
               t.remark as remark
        from inv_transfer_item i
        join inv_transfer t on t.id = i.transfer_id
        left join md_warehouse wf on wf.id = t.from_warehouse_id
        left join md_warehouse wt on wt.id = t.to_warehouse_id
        left join md_item m on m.id = i.item_id
        where t.del_flag = '0'
          <if test="transferNo != null and transferNo != ''"> and t.transfer_no like concat('%', #{transferNo}, '%') </if>
          <if test="fromWarehouseId != null"> and t.from_warehouse_id = #{fromWarehouseId} </if>
          <if test="toWarehouseId != null"> and t.to_warehouse_id = #{toWarehouseId} </if>
          <if test="status != null and status != ''"> and t.status = #{status} </if>
        order by t.transfer_no desc, i.id
        </script>
        """)
    List<TransferLineExportVo> exportLines(@Param("transferNo") String transferNo,
                                           @Param("fromWarehouseId") Long fromWarehouseId,
                                           @Param("toWarehouseId") Long toWarehouseId,
                                           @Param("status") String status);
}
