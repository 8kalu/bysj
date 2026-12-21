package org.dromara.erp.domain.vo;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 已提交的建单结果，仅供原提交人重试时查询。 */
public record PoConfirmationVo(Long orderId, String orderNo, BigDecimal exchangeRate,
                               BigDecimal amountBase, String sessionId, LocalDateTime confirmedAt) {
}
