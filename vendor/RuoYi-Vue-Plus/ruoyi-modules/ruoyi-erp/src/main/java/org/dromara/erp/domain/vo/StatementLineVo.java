package org.dromara.erp.domain.vo;

import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 供应商对账单明细行（一张入库单一行）。
 *
 * <p>金额口径：原币金额 = Σ 实收数量 × 订单行单价；
 * 本位币金额 = 原币金额 × 订单汇率。红冲单由 Service 取负。</p>
 *
 * @author erp
 */
@Data
public class StatementLineVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private Long receiptId;

    private String receiptNo;

    /** yyyy-MM-dd */
    private String receiptDate;

    /** 1 已过账 / 2 已红冲 */
    private String status;

    private String statusText;

    private String reverseType;

    private String reverseTime;

    private Long orderId;

    private String orderNo;

    private Long supplierId;

    private String supplierName;

    private String currency;

    private BigDecimal exchangeRate;

    /** 原币金额（红冲后为负） */
    private BigDecimal amount;

    /** 本位币金额（红冲后为负） */
    private BigDecimal amountBase;

    /** 该单据的入库明细行数 */
    private Long lineCount;
}
