package org.dromara.erp.domain.vo.export;

import lombok.Data;
import org.apache.fesod.sheet.annotation.ExcelIgnoreUnannotated;
import org.apache.fesod.sheet.annotation.ExcelProperty;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 销售出库明细导出行
 *
 * @author erp
 */
@Data
@ExcelIgnoreUnannotated
public class ShipmentLineExportVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @ExcelProperty("出库单号")
    private String shipmentNo;

    @ExcelProperty("出库日期")
    private String shipmentDate;

    @ExcelProperty("销售订单")
    private String orderNo;

    @ExcelProperty("客户")
    private String customerName;

    @ExcelProperty("仓库")
    private String warehouseName;

    @ExcelProperty("状态")
    private String statusText;

    @ExcelProperty("物流渠道")
    private String logisticsChannel;

    @ExcelProperty("运单号")
    private String trackingNo;

    @ExcelProperty("物料编码")
    private String itemCode;

    @ExcelProperty("物料名称")
    private String itemName;

    @ExcelProperty("规格")
    private String spec;

    @ExcelProperty("单位")
    private String unit;

    @ExcelProperty("应发数量")
    private BigDecimal shouldQty;

    @ExcelProperty("实发数量")
    private BigDecimal realQty;

    @ExcelProperty("差异原因")
    private String diffReason;
}
