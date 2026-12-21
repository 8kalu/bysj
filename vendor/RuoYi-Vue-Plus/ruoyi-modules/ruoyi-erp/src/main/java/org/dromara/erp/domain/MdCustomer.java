package org.dromara.erp.domain;

import org.dromara.common.mybatis.core.domain.BaseEntity;
import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;
import lombok.EqualsAndHashCode;

import java.io.Serial;

/**
 * 客户主数据对象 md_customer
 *
 * @author zhanghan
 * @date 2026-10-18 16:53:49
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("md_customer")
public class MdCustomer extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @TableId(value = "id")
    private Long id;

    /**
     * 客户编码
     */
    private String customerCode;

    /**
     * 客户名称
     */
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
     * 删除标志（0存在 1删除）
     */
    @TableLogic
    private String delFlag;

    /**
     * 备注
     */
    private String remark;


}
