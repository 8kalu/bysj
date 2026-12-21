package org.dromara.erp.domain.vo.export;

import lombok.Data;
import org.apache.fesod.sheet.annotation.ExcelIgnoreUnannotated;
import org.apache.fesod.sheet.annotation.ExcelProperty;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 库存调拨明细导出行（一行 = 一条明细，M2-05）。
 *
 * @author erp
 */
@Data
@ExcelIgnoreUnannotated
public class TransferLineExportVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @ExcelProperty("调拨单号")
    private String transferNo;

    @ExcelProperty("调拨日期")
    private String transferDate;

    @ExcelProperty("源仓")
    private String fromWarehouseName;

    @ExcelProperty("目标仓")
    private String toWarehouseName;

    @ExcelProperty("物料编码")
    private String itemCode;

    @ExcelProperty("物料名称")
    private String itemName;

    @ExcelProperty("数量")
    private BigDecimal qty;

    @ExcelProperty("状态")
    private String statusText;

    @ExcelProperty("备注")
    private String remark;
}
