package org.dromara.erp.domain.vo;

import org.dromara.erp.domain.MdCustomer;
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
 * 客户主数据视图对象 md_customer
 *
 * @author zhanghan
 * @date 2026-10-18 16:53:49
 */
@Data
@ExcelIgnoreUnannotated
@AutoMapper(target = MdCustomer.class)
public class MdCustomerVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @ExcelProperty(value = "主键")
    private Long id;

    /**
     * 客户编码
     */
    @ExcelProperty(value = "客户编码")
    private String customerCode;

    /**
     * 客户名称
     */
    @ExcelProperty(value = "客户名称")
    private String customerName;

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
    @ExcelProperty(value = "收货地址")
    private String address;

    @ExcelProperty(value = "税号/VAT")
    private String taxNo;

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
     * 来源平台（AMZ/SHOPEE/TIKTOK/WEB）
     */
    @ExcelProperty(value = "来源平台", converter = ExcelDictConvert.class)
    @ExcelDictFormat(readConverterExp = "A=MZ/SHOPEE/TIKTOK/WEB")
    private String platform;

    /**
     * 平台店铺账号
     */
    @ExcelProperty(value = "平台店铺账号")
    private String platformAccount;

    /**
     * 账期(天)
     */
    @ExcelProperty(value = "账期(天)")
    private Integer creditDays;

    /**
     * 等级（A/B/C）
     */
    @ExcelProperty(value = "等级", converter = ExcelDictConvert.class)
    @ExcelDictFormat(readConverterExp = "A=/B/C")
    private String level;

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
