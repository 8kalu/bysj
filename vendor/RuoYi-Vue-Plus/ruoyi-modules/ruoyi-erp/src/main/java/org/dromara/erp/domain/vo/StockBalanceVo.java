package org.dromara.erp.domain.vo;

import java.math.BigDecimal;
import org.dromara.erp.domain.StockBalance;
import org.apache.fesod.sheet.annotation.ExcelIgnoreUnannotated;
import org.apache.fesod.sheet.annotation.ExcelProperty;
import org.dromara.common.excel.annotation.ExcelDictFormat;
import org.dromara.common.excel.convert.ExcelDictConvert;
import org.dromara.common.translation.annotation.Translation;
import org.dromara.common.translation.constant.TransConstant;
import io.github.linpeilie.annotations.AutoMapper;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.time.LocalDateTime;

/**
 * 库存余额视图对象 inv_stock
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@ExcelIgnoreUnannotated
@AutoMapper(target = StockBalance.class)
public class StockBalanceVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @ExcelProperty(value = "主键")
    private Long id;

    /**
     * 物料ID
     */
    @ExcelProperty(value = "物料ID")
    private Long itemId;

    /**
     * 仓库ID
     */
    @ExcelProperty(value = "仓库ID")
    private Long warehouseId;

    /**
     * 批次号
     */
    @ExcelProperty(value = "批次号")
    private String batchNo;

    /**
     * 现有数量
     */
    @ExcelProperty(value = "现有数量")
    private BigDecimal qty;

    /**
     * 锁定数量
     */
    @ExcelProperty(value = "锁定数量")
    private BigDecimal lockedQty;


}
