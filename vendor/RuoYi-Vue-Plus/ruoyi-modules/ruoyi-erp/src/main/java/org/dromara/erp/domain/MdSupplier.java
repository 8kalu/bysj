package org.dromara.erp.domain;

import org.dromara.common.mybatis.core.domain.BaseEntity;
import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;
import lombok.EqualsAndHashCode;

import java.io.Serial;

/**
 * 供应商主数据对象 md_supplier
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("md_supplier")
public class MdSupplier extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @TableId(value = "id")
    private Long id;

    /**
     * 供应商编码
     */
    private String supplierCode;

    /**
     * 供应商名称
     */
    private String supplierName;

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
     * 供应商地址
     */
    private String address;

    /**
     * 税号
     */
    private String taxNo;

    /**
     * 供应商等级（A/B/C）
     */
    private String level;

    /**
     * 账期(天)
     */
    private Integer paymentDays;

    /**
     * 国家代码
     */
    private String country;

    /**
     * 结算币种
     */
    private String currency;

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
