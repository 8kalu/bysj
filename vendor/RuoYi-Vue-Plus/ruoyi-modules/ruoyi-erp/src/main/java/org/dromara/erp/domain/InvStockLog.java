package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;

/**
 * 库存流水 inv_stock_log
 *
 * <p>库存变动的唯一凭证，只增不改。</p>
 *
 * <p>一条流水可能只动锁定（销售订单审核时的预留），也可能只动物理库存
 * （采购入库），出库过账则两者同时变动。因此分两组字段：</p>
 * <ul>
 *   <li>{@code changeQty} / {@code beforeQty} / {@code afterQty}：物理库存</li>
 *   <li>{@code changeLocked} / {@code beforeLocked}：锁定库存</li>
 * </ul>
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("inv_stock_log")
public class InvStockLog extends BaseEntity {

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

    /** 业务类型（PURCHASE_IN/SALE_OUT/SALE_RESERVE/SALE_RELEASE/ADJUST） */
    private String bizType;

    /** 业务单号 */
    private String bizNo;

    /** 物理库存变动量（正入负出） */
    private BigDecimal changeQty;

    /** 锁定变动量（正锁定 负释放） */
    private BigDecimal changeLocked;

    /** 变动前数量 */
    private BigDecimal beforeQty;

    /** 变动后数量 */
    private BigDecimal afterQty;

    /** 变动前锁定量 */
    private BigDecimal beforeLocked;

    /** 操作人 */
    /** 本次变动单价（成本预留） */
    private BigDecimal unitCost;

    /** 本次变动金额（成本预留） */
    private BigDecimal amount;

    private Long operatorId;
}
