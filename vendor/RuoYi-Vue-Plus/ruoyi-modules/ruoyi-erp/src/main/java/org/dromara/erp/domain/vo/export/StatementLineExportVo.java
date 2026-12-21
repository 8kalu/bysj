package org.dromara.erp.domain.vo.export;

import lombok.Data;
import org.apache.fesod.sheet.annotation.ExcelIgnoreUnannotated;
import org.apache.fesod.sheet.annotation.ExcelProperty;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 供应商对账单导出行。
 *
 * @author erp
 */
@Data
@ExcelIgnoreUnannotated
public class StatementLineExportVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @ExcelProperty("入库单号")
    private String receiptNo;

    @ExcelProperty("入库日期")
    private String receiptDate;

    @ExcelProperty("供应商")
    private String supplierName;

    @ExcelProperty("采购订单")
    private String orderNo;

    @ExcelProperty("币种")
    private String currency;

    @ExcelProperty("汇率")
    private BigDecimal exchangeRate;

    @ExcelProperty("原币金额")
    private BigDecimal amount;

    @ExcelProperty("本位币金额")
    private BigDecimal amountBase;

    @ExcelProperty("状态")
    private String statusText;

    @ExcelProperty("红冲类型")
    private String reverseType;

    @ExcelProperty("明细行数")
    private Long lineCount;
}
