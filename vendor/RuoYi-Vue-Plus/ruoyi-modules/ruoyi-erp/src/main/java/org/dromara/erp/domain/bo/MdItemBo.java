package org.dromara.erp.domain.bo;

import org.dromara.erp.domain.MdItem;
import org.dromara.common.core.validate.AddGroup;
import org.dromara.common.core.validate.EditGroup;
import io.github.linpeilie.annotations.AutoMapper;
import java.io.Serial;
import java.io.Serializable;
import lombok.Data;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

/**
 * 物料主数据业务对象 md_item
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@AutoMapper(target = MdItem.class, reverseConvertGenerate = false)
public class MdItemBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @NotNull(message = "主键不能为空", groups = { EditGroup.class })
    private Long id;

    /**
     * 物料编码
     */
    @NotBlank(message = "物料编码不能为空", groups = { AddGroup.class, EditGroup.class })
    private String itemCode;

    /**
     * 物料名称
     */
    @NotBlank(message = "物料名称不能为空", groups = { AddGroup.class, EditGroup.class })
    private String itemName;

    /**
     * 规格型号
     */
    private String spec;

    /**
     * 计量单位
     */
    private String unit;

    /**
     * 物料类别
     */
    private String category;

    /**
     * 安全库存
     */
    private BigDecimal safetyStock;

    /**
     * 标准单价
     */
    private BigDecimal standardPrice;

    /**
     * 海关HS编码
     */
    private String hsCode;

    /**
     * 原产国代码
     */
    private String originCountry;

    /**
     * 单件毛重(kg)
     */
    private BigDecimal weight;

    /**
     * 单件体积(m3)
     */
    private BigDecimal volume;

    /**
     * 状态（0正常 1停用）
     */
    private String status;

    /**
     * 备注
     */
    private String remark;


}
