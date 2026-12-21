package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;

/**
 * 销售出库单明细 so_shipment_item
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("so_shipment_item")
public class SoShipmentItem extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 出库单ID */
    private Long shipmentId;

    /** 关联销售订单明细ID */
    private Long orderItemId;

    /** 物料ID */
    private Long itemId;

    /** 应发数量 */
    private BigDecimal shouldQty;

    /** 实发数量 */
    private BigDecimal realQty;

    /** 差异原因 */
    private String diffReason;
}
