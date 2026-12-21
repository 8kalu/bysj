package org.dromara.erp.domain.bo;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 销售订单明细入参
 *
 * @author erp
 */
@Data
public class SoOrderItemBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 物料ID */
    @NotNull(message = "物料不能为空")
    private Long itemId;

    /** 销售数量 */
    @NotNull(message = "销售数量不能为空")
    @DecimalMin(value = "0.0001", message = "销售数量必须大于0")
    private BigDecimal qty;

    /** 单价 */
    @NotNull(message = "单价不能为空")
    @DecimalMin(value = "0", message = "单价不能为负")
    private BigDecimal price;
}
