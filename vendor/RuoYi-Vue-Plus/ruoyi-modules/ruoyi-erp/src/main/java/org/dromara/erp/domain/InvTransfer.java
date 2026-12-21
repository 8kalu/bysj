package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import lombok.EqualsAndHashCode;
import org.dromara.common.mybatis.core.domain.BaseEntity;

import java.io.Serial;
import java.util.Date;

/**
 * 库存调拨单 inv_transfer（M2-05）。
 *
 * <p>状态机：0 草稿 → 1 已过账 → 2 已红冲；草稿不动库存，
 * 过账 / 红冲都只经 {@link org.dromara.erp.service.InvStockService#change} 写流水，
 * 保证「余额是流水汇总」这条库存铁律不被绕过。</p>
 *
 * <p>调拨不改变资产总额，所以没有单价、币种、汇率、金额字段。</p>
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("inv_transfer")
public class InvTransfer extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 调拨单号（TR + yyyyMMdd + 雪花ID后8位） */
    private String transferNo;

    /** 源仓库ID */
    private Long fromWarehouseId;

    /** 目标仓库ID */
    private Long toWarehouseId;

    /** 调拨日期 */
    private Date transferDate;

    /** 状态：0 草稿 / 1 已过账 / 2 已红冲 */
    private String status;

    /** 经办人 */
    private Long operatorId;

    /** 过账时间 */
    private Date postTime;

    /** 红冲时间 */
    private Date reverseTime;

    /** 红冲人 */
    private Long reverseBy;

    /** 红冲说明 */
    private String reverseReason;

    /** 红冲类型：MISTAKE 纠正错误 / RETURN 退回 */
    private String reverseType;

    /** 备注 */
    private String remark;

    /** 删除标志（0存在 1删除） */
    @TableLogic
    private String delFlag;
}
