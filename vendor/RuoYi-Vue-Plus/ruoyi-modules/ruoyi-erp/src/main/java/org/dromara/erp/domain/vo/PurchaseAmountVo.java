package org.dromara.erp.domain.vo;

import java.math.BigDecimal;

/** 已审核采购订单的本位币总额及单数。 */
public record PurchaseAmountVo(BigDecimal amountBase, long orderCount) {
}
