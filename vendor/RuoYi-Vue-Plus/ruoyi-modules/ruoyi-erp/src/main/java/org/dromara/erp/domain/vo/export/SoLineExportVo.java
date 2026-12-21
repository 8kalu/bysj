package org.dromara.erp.domain.vo.export;

import lombok.Data;
import org.apache.fesod.sheet.annotation.ExcelIgnoreUnannotated;
import org.apache.fesod.sheet.annotation.ExcelProperty;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 销售订单明细导出行
 *
 * @author erp
 */
@Data
@ExcelIgnoreUnannotated
public class SoLineExportVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @ExcelProperty("订单号")
    private String orderNo;

    @ExcelProperty("下单日期")
    private String orderDate;

    @ExcelProperty("客户")
    private String customerName;

    @ExcelProperty("仓库")
    private String warehouseName;

    @ExcelProperty("币种")
    private String currency;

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

    @ExcelProperty("数量")
    private BigDecimal qty;

    @ExcelProperty("单价")
    private BigDecimal price;

    @ExcelProperty("金额")
    private BigDecimal amount;

    @ExcelProperty("已发货")
    private BigDecimal shippedQty;
}
