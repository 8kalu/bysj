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
 * 销售出库单 so_shipment
 *
 * @author erp
 */
@Data
@EqualsAndHashCode(callSuper = true)
@TableName("so_shipment")
public class SoShipment extends BaseEntity {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 出库单号 */
    private String shipmentNo;

    /** 关联销售订单ID */
    private Long orderId;

    /** 发货仓库ID */
    private Long warehouseId;

    /** 出库日期 */
    private Date shipmentDate;

    /** 状态（0草稿 1已过账） */
    private String status;

    /** 物流单号 */
    private String trackingNo;

    /** 物流渠道 */
    private String logisticsChannel;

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

    /** 红冲类型：MISTAKE 纠正错误 / RETURN 客户退货 */
    private String reverseType;

    /** 删除标志 */
    @TableLogic
    private String delFlag;

    /** 备注 */
    private String remark;
}
