package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.dromara.common.mybatis.core.mapper.BaseMapperPlus;
import org.dromara.erp.domain.SoShipmentItem;

import java.util.List;

/**
 * 销售出库单明细 Mapper
 *
 * @author erp
 */
public interface SoShipmentItemMapper extends BaseMapperPlus<SoShipmentItem, SoShipmentItem> {

    @Select("select * from so_shipment_item where shipment_id = #{shipmentId}")
    List<SoShipmentItem> selectByShipmentId(@Param("shipmentId") Long shipmentId);
}
