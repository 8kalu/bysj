package org.dromara.erp.domain.vo;

import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 库存预警行：可用量低于安全库存的物料
 *
 * @author erp
 */
@Data
public class StockAlertVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private Long itemId;

    private String itemCode;

    private String itemName;

    private String spec;

    private String unit;

    private Long warehouseId;

    private String warehouseName;

    /** 现存量 */
    private BigDecimal qty;

    /** 锁定量 */
    private BigDecimal lockedQty;

    /** 可用量 = qty - lockedQty */
    private BigDecimal availableQty;

    /** 安全库存 */
    private BigDecimal safetyStock;

    /** 缺口 = safetyStock - availableQty */
    private BigDecimal shortage;
}
