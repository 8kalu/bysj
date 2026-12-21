package org.dromara.erp.domain.bo;

import com.fasterxml.jackson.annotation.JsonFormat;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.util.Date;
import java.util.List;

/**
 * 入库单创建入参
 *
 * @author erp
 */
@Data
public class ReceiptSaveBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 关联采购订单ID */
    @NotNull(message = "采购订单不能为空")
    private Long orderId;

    /** 收货仓库ID */
    @NotNull(message = "收货仓库不能为空")
    private Long warehouseId;

    /** 入库日期 */
    @NotNull(message = "入库日期不能为空")
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date receiptDate;

    /** 备注 */
    private String remark;

    /** 明细 */
    @Valid
    @NotEmpty(message = "入库明细不能为空")
    private List<ReceiptItemBo> items;
}
