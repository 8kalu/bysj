package org.dromara.erp.domain;

import org.dromara.common.mybatis.core.domain.BaseEntity;
import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;
import lombok.EqualsAndHashCode;
import java.math.BigDecimal;

import java.io.Serial;

/**
 * 物料主数据对象 md_item
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("md_item")
public class MdItem extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @TableId(value = "id")
    private Long id;

    /**
     * 物料编码
     */
    private String itemCode;

    /**
     * 物料名称
     */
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
     * 删除标志（0存在 1删除）
     */
    @TableLogic
    private String delFlag;

    /**
     * 备注
     */
    private String remark;


}
