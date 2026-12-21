package org.dromara.erp.domain;

import org.dromara.common.mybatis.core.domain.BaseEntity;
import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;
import lombok.EqualsAndHashCode;

import java.io.Serial;

/**
 * 仓库主数据对象 md_warehouse
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("md_warehouse")
public class MdWarehouse extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @TableId(value = "id")
    private Long id;

    /**
     * 仓库编码
     */
    private String warehouseCode;

    /**
     * 仓库名称
     */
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
     * 删除标志（0存在 1删除）
     */
    @TableLogic
    private String delFlag;

    /**
     * 备注
     */
    private String remark;


}
