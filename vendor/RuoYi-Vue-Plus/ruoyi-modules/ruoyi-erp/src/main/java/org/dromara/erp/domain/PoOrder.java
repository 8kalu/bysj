package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.math.BigDecimal;
import java.util.Date;

/**
 * 采购订单 po_order
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("po_order")
public class PoOrder extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 采购订单号 */
    private String orderNo;

    /** 供应商ID */
    private Long supplierId;

    /** 下单日期 */
    private Date orderDate;

    /** 期望到货日期 */
    private Date expectDate;

    /** 状态（0草稿 1已审核 2部分入库 3全部入库 4已关闭） */
    private String status;

    /** 总数量 */
    private BigDecimal totalQty;

    /** 总金额（原币） */
    private BigDecimal totalAmount;

    /** 币种 */
    private String currency;

    /** 汇率（对本位币） */
    private BigDecimal exchangeRate;

    /** 本币金额 */
    private BigDecimal amountBase;

    /** 审核人 */
    private Long auditorId;

    /** 审核时间 */
    private Date auditTime;

    /** 关闭时间 */
    private Date closeTime;

    /** 删除标志（0存在 1删除） */
    @TableLogic
    private String delFlag;

    /** 备注 */
    private String remark;
}
