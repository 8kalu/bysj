package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;

/**
 * 库存调拨单明细 inv_transfer_item（M2-05）。
 *
 * <p>同一物料在建单时合并成一行，避免过账时对同一库存行重复加锁。</p>
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("inv_transfer_item")
public class InvTransferItem extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 调拨单ID */
    private Long transferId;

    /** 物料ID */
    private Long itemId;

    /** 调拨数量 */
    private BigDecimal qty;

    /** 行备注 */
    private String remark;
}
