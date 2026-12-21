package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;

/**
 * 库存余额 inv_stock
 *
 * <p>这是流水的汇总结果，<b>禁止直接修改数字</b>，
 * 所有变动必须经由 {@code InvStockService#change} 写入流水。</p>
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("inv_stock")
public class InvStock extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 物料ID */
    private Long itemId;

    /** 仓库ID */
    private Long warehouseId;

    /** 批次号 */
    private String batchNo;

    /** 现有数量 */
    private BigDecimal qty;

    /** 锁定数量 */
    private BigDecimal lockedQty;
}
