package org.dromara.erp.domain.bo;

import org.dromara.erp.domain.MdSupplier;
import org.dromara.common.core.validate.AddGroup;
import org.dromara.common.core.validate.EditGroup;
import io.github.linpeilie.annotations.AutoMapper;
import java.io.Serial;
import java.io.Serializable;
import lombok.Data;
import jakarta.validation.constraints.*;

/**
 * 供应商主数据业务对象 md_supplier
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@AutoMapper(target = MdSupplier.class, reverseConvertGenerate = false)
public class MdSupplierBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @NotNull(message = "主键不能为空", groups = { EditGroup.class })
    private Long id;

    /**
     * 供应商编码
     */
    @NotBlank(message = "供应商编码不能为空", groups = { AddGroup.class, EditGroup.class })
    private String supplierCode;

    /**
     * 供应商名称
     */
    @NotBlank(message = "供应商名称不能为空", groups = { AddGroup.class, EditGroup.class })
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
     * 备注
     */
    private String remark;


}
