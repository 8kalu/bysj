package org.dromara.erp.domain.enums;

import lombok.AllArgsConstructor;
import lombok.Getter;

import java.util.Arrays;

/**
 * 采购订单状态机
 *
 * <pre>
 *   审核            首次入库           收满
 * 草稿 ──→ 已审核 ──→ 部分入库 ──→ 全部入库
 *            │            │             │
 *            └────────────┴─────────────┘
 *                         │ 手动关闭
 *                         ▼
 *                      已关闭
 * </pre>
 *
 * @author erp
 */
@Getter
@AllArgsConstructor
public enum PoStatus {

    DRAFT("0", "草稿"),
    AUDITED("1", "已审核"),
    PARTIAL("2", "部分入库"),
    DONE("3", "全部入库"),
    CLOSED("4", "已关闭");

    private final String code;
    private final String label;

    public static PoStatus of(String code) {
        return Arrays.stream(values())
            .filter(e -> e.code.equals(code))
            .findFirst()
            .orElse(null);
    }

    /**
     * 仅草稿状态可编辑
     */
    public static boolean editable(String code) {
        return DRAFT.code.equals(code);
    }

    /**
     * 已审核 / 部分入库 允许继续入库
     */
    public static boolean receivable(String code) {
        return AUDITED.code.equals(code) || PARTIAL.code.equals(code);
    }
}
