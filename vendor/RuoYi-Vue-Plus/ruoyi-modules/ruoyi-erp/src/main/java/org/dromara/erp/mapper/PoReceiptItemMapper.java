package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.PoReceiptItem;

import java.util.List;

/**
 * 采购入库单明细 Mapper
 *
 * @author erp
 */
public interface PoReceiptItemMapper extends BaseMapperPlus<PoReceiptItem, PoReceiptItem> {

    @Select("select * from po_receipt_item where receipt_id = #{receiptId}")
    List<PoReceiptItem> selectByReceiptId(@Param("receiptId") Long receiptId);
}
