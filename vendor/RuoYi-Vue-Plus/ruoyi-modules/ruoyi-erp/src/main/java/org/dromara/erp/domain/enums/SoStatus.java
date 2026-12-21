package org.dromara.erp.domain.enums;

import lombok.AllArgsConstructor;
import lombok.Getter;

import java.util.Arrays;

/**
 * 销售订单状态机（与采购单对齐）
 *
 * <pre>
 *   审核(占库存)      首次出库           发完
 * 草稿 ──→ 已审核 ──→ 部分发货 ──→ 全部发货
 *            │            │             │
 *            └────────────┴─────────────┘
 *                         │ 关闭(释放剩余预留)
 *                         ▼
 *                      已关闭
 * </pre>
 *
 * @author erp
 */
@Getter
@AllArgsConstructor
public enum SoStatus {

    DRAFT("0", "草稿"),
    AUDITED("1", "已审核"),
    PARTIAL("2", "部分发货"),
    DONE("3", "全部发货"),
    CLOSED("4", "已关闭");

    private final String code;
    private final String label;

    public static SoStatus of(String code) {
        return Arrays.stream(values()).filter(e -> e.code.equals(code)).findFirst().orElse(null);
    }

    public static boolean editable(String code) {
        return DRAFT.code.equals(code);
    }

    /** 已审核 / 部分发货 允许继续出库 */
    public static boolean shippable(String code) {
        return AUDITED.code.equals(code) || PARTIAL.code.equals(code);
    }

    public static String labelOf(String code) {
        SoStatus s = of(code);
        return s == null ? code : s.getLabel();
    }
}
