package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;

/**
 * 销售订单明细 so_order_item
 *
 * <p>{@code shippedQty} 是钩稽字段：由出库过账累加，与 {@code qty} 共同决定订单状态。</p>
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("so_order_item")
public class SoOrderItem extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 销售订单ID */
    private Long orderId;

    /** 行号 */
    private Integer lineNo;

    /** 物料ID */
    private Long itemId;

    /** 销售数量 */
    private BigDecimal qty;

    /** 单价（原币） */
    private BigDecimal price;

    /** 金额（原币） */
    private BigDecimal amount;

    /** 已发货数量 */
    private BigDecimal shippedQty;
}
