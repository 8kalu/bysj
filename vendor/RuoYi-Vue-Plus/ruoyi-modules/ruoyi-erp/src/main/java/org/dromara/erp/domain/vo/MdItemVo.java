package org.dromara.erp.domain.vo;

import java.math.BigDecimal;
import org.dromara.erp.domain.MdItem;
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
 * 物料主数据视图对象 md_item
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@ExcelIgnoreUnannotated
@AutoMapper(target = MdItem.class)
public class MdItemVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @ExcelProperty(value = "主键")
    private Long id;

    /**
     * 物料编码
     */
    @ExcelProperty(value = "物料编码")
    private String itemCode;

    /**
     * 物料名称
     */
    @ExcelProperty(value = "物料名称")
    private String itemName;

    /**
     * 规格型号
     */
    @ExcelProperty(value = "规格型号")
    private String spec;

    /**
     * 计量单位
     */
    @ExcelProperty(value = "计量单位")
    private String unit;

    /**
     * 物料类别
     */
    @ExcelProperty(value = "物料类别")
    private String category;

    /**
     * 安全库存
     */
    @ExcelProperty(value = "安全库存")
    private BigDecimal safetyStock;

    /**
     * 标准单价
     */
    @ExcelProperty(value = "标准单价")
    private BigDecimal standardPrice;

    /**
     * 海关HS编码
     */
    @ExcelProperty(value = "海关HS编码")
    private String hsCode;

    /**
     * 原产国代码
     */
    @ExcelProperty(value = "原产国代码")
    private String originCountry;

    /**
     * 单件毛重(kg)
     */
    @ExcelProperty(value = "单件毛重(kg)")
    private BigDecimal weight;

    /**
     * 单件体积(m3)
     */
    @ExcelProperty(value = "单件体积(m3)")
    private BigDecimal volume;

    /**
     * 状态（0正常 1停用）
     */
    @ExcelProperty(value = "状态", converter = ExcelDictConvert.class)
    @ExcelDictFormat(readConverterExp = "0=正常,1=停用")
    private String status;

    /**
     * 备注
     */
    @ExcelProperty(value = "备注")
    private String remark;


}
