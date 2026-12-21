package org.dromara.erp.service;

import org.dromara.common.core.exception.ServiceException;

import java.math.BigDecimal;

/**
 * 双币口径统一守门（M2-06）。
 *
 * <p>需求基线 §5：汇率录入时手填，不建汇率表、不接汇率 API；
 * 汇总一律用 amount_base = 原币金额 × 汇率。
 * scripts/erp_currency_check.py 把「currency &lt;&gt; 'CNY' AND exchange_rate = 1」判为脏单，
 * 所以这里在落库前把造脏单的入口堵死，覆盖前端 / 助理草稿 / 直接调接口三条路径。</p>
 */
public final class ErpRateRule {

    private static final String BASE_CURRENCY = "CNY";

    private ErpRateRule() {
    }

    /**
     * 解析并校验订单汇率。
     *
     * @param boCurrency     入参币种（可空；空时按往来单位档案币种）
     * @param partyCurrency  供应商 / 客户档案币种
     * @param rate           入参汇率（可空）
     * @return 最终写入订单的汇率
     */
    public static BigDecimal resolve(String boCurrency, String partyCurrency, BigDecimal rate) {
        String currency = (boCurrency == null || boCurrency.isBlank()) ? partyCurrency : boCurrency;
        boolean foreign = currency != null && !currency.isBlank()
            && !BASE_CURRENCY.equalsIgnoreCase(currency.trim());
        if (!foreign) {
            return rate == null ? BigDecimal.ONE : rate;
        }
        if (rate == null || rate.compareTo(BigDecimal.ZERO) <= 0 || rate.compareTo(BigDecimal.ONE) == 0) {
            throw new ServiceException("外币订单（" + currency.trim() + "）必须录入有效汇率，不能留空、为 0 或为 1");
        }
        return rate;
    }
}
