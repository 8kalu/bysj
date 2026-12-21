package org.dromara.erp.domain.bo;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 无单收发货明细入参（M2-04）。
 *
 * <p>不关联任何订单行，因此只有「物料 + 数量」两列，
 * 与前端 2 列文本批量粘贴一一对应；整单用途写在主表 remark 里。</p>
 *
 * @author erp
 */
@Data
public class UnorderedDocItemBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 物料ID */
    @NotNull(message = "物料不能为空")
    private Long itemId;

    /** 数量（入库为正、出库为正，方向由单据类型决定） */
    @NotNull(message = "数量不能为空")
    @DecimalMin(value = "0.0001", message = "数量必须大于0")
    private BigDecimal qty;
}
