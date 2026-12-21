package org.dromara.erp.domain.vo;

import java.math.BigDecimal;

/** 已提交的建单结果，仅供原提交人重试时查询。 */
public record PoConfirmationVo(Long orderId, BigDecimal exchangeRate) {
}
