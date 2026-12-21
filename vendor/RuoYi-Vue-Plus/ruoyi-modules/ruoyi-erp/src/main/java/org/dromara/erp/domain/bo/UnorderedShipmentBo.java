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
 * 无单出库单创建入参（M2-04，方案 B 独立接口）。
 *
 * @author erp
 */
@Data
public class UnorderedShipmentBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 发货仓库ID */
    @NotNull(message = "发货仓库不能为空")
    private Long warehouseId;

    /** 出库日期 */
    @NotNull(message = "出库日期不能为空")
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date shipmentDate;

    /** 用途备注（样品 / 补发 / 报损等；D2-B 不新增往来单位列） */
    private String remark;

    /** 明细 */
    @Valid
    @NotEmpty(message = "出库明细不能为空")
    private List<UnorderedDocItemBo> items;
}
