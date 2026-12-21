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
 * 调拨单创建入参（M2-05）。
 *
 * @author erp
 */
@Data
public class TransferSaveBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 源仓库ID */
    @NotNull(message = "源仓库不能为空")
    private Long fromWarehouseId;

    /** 目标仓库ID */
    @NotNull(message = "目标仓库不能为空")
    private Long toWarehouseId;

    /** 调拨日期 */
    @NotNull(message = "调拨日期不能为空")
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date transferDate;

    /** 备注 */
    private String remark;

    /** 明细 */
    @Valid
    @NotEmpty(message = "调拨明细不能为空")
    private List<TransferItemBo> items;
}
