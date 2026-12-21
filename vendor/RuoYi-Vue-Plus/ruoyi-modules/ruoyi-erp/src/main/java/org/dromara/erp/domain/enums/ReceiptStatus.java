package org.dromara.erp.domain.enums;

import lombok.AllArgsConstructor;
import lombok.Getter;

/**
 * 入库单状态
 *
 * @author erp
 */
@Getter
@AllArgsConstructor
public enum ReceiptStatus {

    DRAFT("0", "草稿"),
    POSTED("1", "已过账");

    private final String code;
    private final String label;

    public static boolean isPosted(String code) {
        return POSTED.code.equals(code);
    }
}
