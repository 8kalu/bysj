package org.dromara.erp.domain.vo;

import org.dromara.erp.domain.MdSupplier;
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
 * 供应商主数据视图对象 md_supplier
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@ExcelIgnoreUnannotated
@AutoMapper(target = MdSupplier.class)
public class MdSupplierVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @ExcelProperty(value = "主键")
    private Long id;

    /**
     * 供应商编码
     */
    @ExcelProperty(value = "供应商编码")
    private String supplierCode;

    /**
     * 供应商名称
     */
    @ExcelProperty(value = "供应商名称")
    private String supplierName;

    /**
     * 联系人
     */
    @ExcelProperty(value = "联系人")
    private String contact;

    /**
     * 联系电话
     */
    @ExcelProperty(value = "联系电话")
    private String phone;

    /**
     * 邮箱
     */
    @ExcelProperty(value = "邮箱")
    private String email;
    @ExcelProperty(value = "供应商地址")
    private String address;

    @ExcelProperty(value = "税号")
    private String taxNo;

    /**
     * 供应商等级（A/B/C）
     */
    @ExcelProperty(value = "供应商等级", converter = ExcelDictConvert.class)
    @ExcelDictFormat(readConverterExp = "A=/B/C")
    private String level;

    /**
     * 账期(天)
     */
    @ExcelProperty(value = "账期(天)")
    private Integer paymentDays;

    /**
     * 国家代码
     */
    @ExcelProperty(value = "国家代码")
    private String country;

    /**
     * 结算币种
     */
    @ExcelProperty(value = "结算币种")
    private String currency;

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
