package org.dromara.erp.domain.enums;

import lombok.AllArgsConstructor;
import lombok.Getter;

/**
 * 库存变动业务类型
 *
 * @author erp
 */
@Getter
@AllArgsConstructor
public enum StockBizType {

    PURCHASE_IN("PURCHASE_IN", "采购入库"),
    SALE_OUT("SALE_OUT", "销售出库"),
    SALE_RESERVE("SALE_RESERVE", "销售锁定"),
    SALE_RELEASE("SALE_RELEASE", "销售释放"),
    ADJUST("ADJUST", "库存调整"),
    TRANSFER_IN("TRANSFER_IN", "调拨入"),
    TRANSFER_OUT("TRANSFER_OUT", "调拨出"),
    RETURN_IN("RETURN_IN", "退货入库"),
    PURCHASE_REVERSE("PURCHASE_REVERSE", "采购红冲"),
    SALE_REVERSE("SALE_REVERSE", "销售红冲"),
    TRANSFER_REVERSE("TRANSFER_REVERSE", "调拨红冲");

    private final String code;
    private final String label;
}
