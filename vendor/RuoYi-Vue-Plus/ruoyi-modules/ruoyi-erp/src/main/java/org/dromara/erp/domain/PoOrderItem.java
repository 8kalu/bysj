package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;
import java.util.Date;

/**
 * 采购订单明细 po_order_item
 *
 * <p>{@code receivedQty} 是钩稽字段：由入库过账累加，
 * 与 {@code qty} 共同决定订单状态。</p>
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("po_order_item")
public class PoOrderItem extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 采购订单ID */
    private Long orderId;

    /** 行号 */
    private Integer lineNo;

    /** 物料ID */
    private Long itemId;

    /** 采购数量 */
    private BigDecimal qty;

    /** 单价（原币） */
    private BigDecimal price;

    /** 金额（原币） */
    private BigDecimal amount;

    /** 行期望到货日期 */
    private Date expectDate;

    /** 已入库数量 */
    private BigDecimal receivedQty;
}
