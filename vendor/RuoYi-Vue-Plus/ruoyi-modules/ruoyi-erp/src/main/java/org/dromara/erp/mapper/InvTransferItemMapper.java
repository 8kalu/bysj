package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.InvTransferItem;

import java.util.List;

/**
 * 库存调拨单明细 Mapper（M2-05）。
 *
 * @author erp
 */
public interface InvTransferItemMapper extends BaseMapperPlus<InvTransferItem, InvTransferItem> {

    @Select("select * from inv_transfer_item where transfer_id = #{transferId} order by id")
    List<InvTransferItem> selectByTransferId(@Param("transferId") Long transferId);
}
