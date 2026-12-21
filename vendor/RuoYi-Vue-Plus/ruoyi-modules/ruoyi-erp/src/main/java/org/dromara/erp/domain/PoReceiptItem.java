package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;

/**
 * 采购入库单明细 po_receipt_item
 *
 * <p>{@code orderItemId} 是钩稽关键：把实收数量挂到订单明细上。</p>
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("po_receipt_item")
public class PoReceiptItem extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 入库单ID */
    private Long receiptId;

    /** 关联采购订单明细ID */
    private Long orderItemId;

    /** 物料ID */
    private Long itemId;

    /** 应收数量 */
    private BigDecimal shouldQty;

    /** 实收数量 */
    private BigDecimal realQty;

    /** 差异原因 */
    private String diffReason;
}
