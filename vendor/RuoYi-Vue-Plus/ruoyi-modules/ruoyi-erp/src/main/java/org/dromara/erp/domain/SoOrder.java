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
 * 销售订单 so_order
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("so_order")
public class SoOrder extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 销售订单号 */
    private String orderNo;

    /** 客户ID */
    private Long customerId;

    /** 发货仓库ID（整单单仓） */
    private Long warehouseId;

    /** 下单日期 */
    private Date orderDate;

    /** 期望发货日期 */
    private Date expectDate;

    /** 平台订单号 */
    private String platformOrderNo;

    /** 状态（0草稿 1已审核 2部分发货 3全部发货 4已关闭） */
    private String status;

    /** 总数量 */
    private BigDecimal totalQty;

    /** 总金额（原币） */
    private BigDecimal totalAmount;

    /** 币种 */
    private String currency;

    /** 汇率 */
    private BigDecimal exchangeRate;

    /** 本币金额 */
    private BigDecimal amountBase;

    /** 审核人 */
    private Long auditorId;

    /** 审核时间 */
    private Date auditTime;

    /** 关闭时间 */
    private Date closeTime;

    /** 删除标志 */
    @TableLogic
    private String delFlag;

    /** 备注 */
    private String remark;
}
