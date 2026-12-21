package org.dromara.erp.domain.bo;

import org.dromara.erp.domain.MdCustomer;
import org.dromara.common.core.validate.AddGroup;
import org.dromara.common.core.validate.EditGroup;
import io.github.linpeilie.annotations.AutoMapper;
import java.io.Serial;
import java.io.Serializable;
import lombok.Data;
import jakarta.validation.constraints.*;

/**
 * 客户主数据业务对象 md_customer
 *
 * @author zhanghan
 * @date 2026-10-18 16:53:49
 */
@Data
@AutoMapper(target = MdCustomer.class, reverseConvertGenerate = false)
public class MdCustomerBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @NotNull(message = "主键不能为空", groups = { EditGroup.class })
    private Long id;

    /**
     * 客户编码
     */
    @NotBlank(message = "客户编码不能为空", groups = { AddGroup.class, EditGroup.class })
    private String customerCode;

    /**
     * 客户名称
     */
    @NotBlank(message = "客户名称不能为空", groups = { AddGroup.class, EditGroup.class })
    private String customerName;

    /**
     * 联系人
     */
    private String contact;

    /**
     * 联系电话
     */
    private String phone;

    /**
     * 邮箱
     */
    private String email;
    /**
     * 收货地址
     */
    private String address;

    /**
     * 税号/VAT
     */
    private String taxNo;

    /**
     * 国家代码
     */
    private String country;

    /**
     * 结算币种
     */
    private String currency;

    /**
     * 来源平台（AMZ/SHOPEE/TIKTOK/WEB）
     */
    private String platform;

    /**
     * 平台店铺账号
     */
    private String platformAccount;

    /**
     * 账期(天)
     */
    private Integer creditDays;

    /**
     * 等级（A/B/C）
     */
    private String level;

    /**
     * 状态（0正常 1停用）
     */
    private String status;

    /**
     * 备注
     */
    private String remark;


}
