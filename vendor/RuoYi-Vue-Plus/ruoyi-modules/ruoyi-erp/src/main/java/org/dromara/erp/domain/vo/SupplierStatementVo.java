package org.dromara.erp.domain.vo;

import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

/**
 * 供应商对账单（按自然月，本位币汇总）。
 *
 * @author erp
 */
@Data
public class SupplierStatementVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** yyyy-MM */
    private String month;

    /** 筛选的供应商，null 表示全部 */
    private Long supplierId;

    private List<StatementLineVo> lines = new ArrayList<>();

    private List<SupplierTotal> bySupplier = new ArrayList<>();

    private List<CurrencyTotal> byCurrency = new ArrayList<>();

    /** 本期应付（本位币净额，可跨币种相加） */
    private BigDecimal totalBase = BigDecimal.ZERO;

    private Integer totalDocs = 0;

    private Integer totalLines = 0;

    @Data
    public static class SupplierTotal implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;

        private Long supplierId;

        private String supplierName;

        private BigDecimal totalBase = BigDecimal.ZERO;

        private Integer docs = 0;
    }

    @Data
    public static class CurrencyTotal implements Serializable {

        @Serial
        private static final long serialVersionUID = 1L;

        private String currency;

        /** 原币净额（同币种相加才有意义） */
        private BigDecimal totalAmount = BigDecimal.ZERO;

        private BigDecimal totalBase = BigDecimal.ZERO;

        private Integer docs = 0;
    }
}
