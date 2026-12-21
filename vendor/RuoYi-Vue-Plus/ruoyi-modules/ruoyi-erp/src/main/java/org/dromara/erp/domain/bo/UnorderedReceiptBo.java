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
 * 无单入库单创建入参（M2-04，方案 B 独立接口）。
 *
 * @author erp
 */
@Data
public class UnorderedReceiptBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 收货仓库ID */
    @NotNull(message = "收货仓库不能为空")
    private Long warehouseId;

    /** 入库日期 */
    @NotNull(message = "入库日期不能为空")
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date receiptDate;

    /** 用途备注（D2-B：往来单位也写在这里，不新增列） */
    private String remark;

    /** 明细 */
    @Valid
    @NotEmpty(message = "入库明细不能为空")
    private List<UnorderedDocItemBo> items;
}
