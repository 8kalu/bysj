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
 * 销售出库单创建入参
 *
 * @author erp
 */
@Data
public class SoShipmentSaveBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 关联销售订单ID */
    @NotNull(message = "销售订单不能为空")
    private Long orderId;

    /** 发货仓库ID（必须与订单的发货仓一致） */
    @NotNull(message = "发货仓库不能为空")
    private Long warehouseId;

    /** 出库日期 */
    @NotNull(message = "出库日期不能为空")
    @JsonFormat(pattern = "yyyy-MM-dd")
    private Date shipmentDate;

    /** 物流单号 */
    private String trackingNo;

    /** 物流渠道 */
    private String logisticsChannel;

    /** 备注 */
    private String remark;

    /** 明细 */
    @Valid
    @NotEmpty(message = "出库明细不能为空")
    private List<SoShipmentItemBo> items;
}
