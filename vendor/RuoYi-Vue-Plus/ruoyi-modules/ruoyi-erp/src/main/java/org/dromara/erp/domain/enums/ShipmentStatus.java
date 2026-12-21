package org.dromara.erp.domain.enums;

import lombok.AllArgsConstructor;
import lombok.Getter;

/**
 * 出库单状态
 *
 * @author erp
 */
@Getter
@AllArgsConstructor
public enum ShipmentStatus {

    DRAFT("0", "草稿"),
    POSTED("1", "已过账"),
    REVERSED("2", "已红冲");

    private final String code;
    private final String label;

    public static boolean isPosted(String code) {
        return POSTED.code.equals(code);
    }
}
