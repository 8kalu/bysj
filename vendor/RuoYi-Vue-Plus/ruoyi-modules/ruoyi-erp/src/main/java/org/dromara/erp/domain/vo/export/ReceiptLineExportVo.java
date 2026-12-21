package org.dromara.erp.domain.vo.export;

import lombok.Data;
import org.apache.fesod.sheet.annotation.ExcelIgnoreUnannotated;
import org.apache.fesod.sheet.annotation.ExcelProperty;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 采购入库明细导出行
 *
 * @author erp
 */
@Data
@ExcelIgnoreUnannotated
public class ReceiptLineExportVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @ExcelProperty("入库单号")
    private String receiptNo;

    @ExcelProperty("入库日期")
    private String receiptDate;

    @ExcelProperty("采购订单")
    private String orderNo;

    @ExcelProperty("供应商")
    private String supplierName;

    @ExcelProperty("仓库")
    private String warehouseName;

    @ExcelProperty("状态")
    private String statusText;

    @ExcelProperty("物料编码")
    private String itemCode;

    @ExcelProperty("物料名称")
    private String itemName;

    @ExcelProperty("规格")
    private String spec;

    @ExcelProperty("单位")
    private String unit;

    @ExcelProperty("应收数量")
    private BigDecimal shouldQty;

    @ExcelProperty("实收数量")
    private BigDecimal realQty;

    @ExcelProperty("差异原因")
    private String diffReason;
}
