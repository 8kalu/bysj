package org.dromara.erp.domain.bo;

import com.fasterxml.jackson.annotation.JsonFormat;
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;
import java.util.List;

/**
 * 销售订单创建入参
 *
 * @author erp
 */
@Data
public class SoOrderSaveBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 客户ID */
    @NotNull(message = "客户不能为空")
    private Long customerId;

    /** 发货仓库ID */
    @NotNull(message = "发货仓库不能为空")
    private Long warehouseId;

    /** 下单日期 */
    @NotNull(message = "下单日期不能为空")
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date orderDate;

    /** 期望发货日期 */
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date expectDate;

    /** 平台订单号 */
    private String platformOrderNo;

    /** 币种 */
    private String currency;

    /** 汇率 */
    @DecimalMin(value = "0", message = "汇率不能为负")
    private BigDecimal exchangeRate;

    /** 备注 */
    private String remark;

    /** 明细 */
    @Valid
    @NotEmpty(message = "订单明细不能为空")
    private List<SoOrderItemBo> items;
}
