package org.dromara.erp.domain.bo;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 入库单明细入参
 *
 * @author erp
 */
@Data
public class ReceiptItemBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 关联采购订单明细ID */
    @NotNull(message = "订单明细不能为空")
    private Long orderItemId;

    /** 实收数量 */
    @NotNull(message = "实收数量不能为空")
    @DecimalMin(value = "0.0001", message = "实收数量必须大于0")
    private BigDecimal realQty;

    /** 差异原因 */
    private String diffReason;
}
