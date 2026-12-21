package org.dromara.erp.domain.bo;

import org.dromara.erp.domain.MdWarehouse;
import org.dromara.common.core.validate.AddGroup;
import org.dromara.common.core.validate.EditGroup;
import io.github.linpeilie.annotations.AutoMapper;
import java.io.Serial;
import java.io.Serializable;
import lombok.Data;
import jakarta.validation.constraints.*;

/**
 * 仓库主数据业务对象 md_warehouse
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@AutoMapper(target = MdWarehouse.class, reverseConvertGenerate = false)
public class MdWarehouseBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @NotNull(message = "主键不能为空", groups = { EditGroup.class })
    private Long id;

    /**
     * 仓库编码
     */
    @NotBlank(message = "仓库编码不能为空", groups = { AddGroup.class, EditGroup.class })
    private String warehouseCode;

    /**
     * 仓库名称
     */
    @NotBlank(message = "仓库名称不能为空", groups = { AddGroup.class, EditGroup.class })
    private String warehouseName;

    /**
     * 仓库类型（1国内仓 2海外仓 3在途仓）
     */
    private String warehouseType;

    /**
     * 所在国家代码
     */
    private String country;

    /**
     * 地址
     */
    private String address;

    /**
     * 状态（0正常 1停用）
     */
    private String status;

    /**
     * 备注
     */
    private String remark;


}
