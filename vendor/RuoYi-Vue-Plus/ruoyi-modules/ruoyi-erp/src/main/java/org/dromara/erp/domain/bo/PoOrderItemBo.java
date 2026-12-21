package org.dromara.erp.domain.bo;

import com.fasterxml.jackson.annotation.JsonFormat;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;

/**
 * 采购订单明细入参
 *
 * @author erp
 */
@Data
public class PoOrderItemBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 物料ID */
    @NotNull(message = "物料不能为空")
    private Long itemId;

    /** 采购数量 */
    @NotNull(message = "采购数量不能为空")
    @DecimalMin(value = "0.0001", message = "采购数量必须大于0")
    private BigDecimal qty;

    /** 单价 */
    @NotNull(message = "单价不能为空")
    @DecimalMin(value = "0", message = "单价不能为负")
    private BigDecimal price;

    /** 期望到货日期 */
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date expectDate;
}
