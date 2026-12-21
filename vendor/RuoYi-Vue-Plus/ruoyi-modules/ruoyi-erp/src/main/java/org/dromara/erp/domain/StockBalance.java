package org.dromara.erp.domain;

import org.dromara.common.mybatis.core.domain.BaseEntity;
import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;
import lombok.EqualsAndHashCode;
import java.math.BigDecimal;

import java.io.Serial;

/**
 * 库存余额对象 inv_stock
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("inv_stock")
public class StockBalance extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @TableId(value = "id")
    private Long id;

    /**
     * 物料ID
     */
    private Long itemId;

    /**
     * 仓库ID
     */
    private Long warehouseId;

    /**
     * 批次号
     */
    private String batchNo;

    /**
     * 现有数量
     */
    private BigDecimal qty;

    /**
     * 锁定数量
     */
    private BigDecimal lockedQty;


}
