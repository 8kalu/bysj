package org.dromara.erp.domain.bo;

import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 调拨单明细入参（M2-05）。
 *
 * @author erp
 */
@Data
public class TransferItemBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 物料ID */
    @NotNull(message = "物料不能为空")
    private Long itemId;

    /** 调拨数量（必须 > 0，Service 内再校验一次） */
    @NotNull(message = "调拨数量不能为空")
    private BigDecimal qty;

    /** 行备注 */
    private String remark;
}
