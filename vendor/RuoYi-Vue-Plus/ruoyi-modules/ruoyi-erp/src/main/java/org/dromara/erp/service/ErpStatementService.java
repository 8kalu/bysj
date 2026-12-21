package org.dromara.erp.service;

import lombok.RequiredArgsConstructor;
import org.dromara.erp.domain.vo.StatementLineVo;
import org.dromara.erp.domain.vo.SupplierStatementVo;
import org.dromara.erp.domain.vo.export.StatementLineExportVo;
import org.dromara.erp.mapper.ErpStatementMapper;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 供应商对账单（M2-01）。
 *
 * <p>只读聚合：红冲单不计入应付（金额置 0，保留明细供追溯）；本位币金额可跨币种相加，
 * 原币金额只按币种分别小计。</p>
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class ErpStatementService {

    private final ErpStatementMapper statementMapper;

    /**
     * 按供应商 + 自然月出对账单。
     *
     * @param month      yyyy-MM
     * @param supplierId null 表示全部供应商
     */
    public SupplierStatementVo supplier(String month, Long supplierId) {
        SupplierStatementVo vo = new SupplierStatementVo();
        vo.setMonth(month);
        vo.setSupplierId(supplierId);

        List<StatementLineVo> lines = statementMapper.statementLines(month, supplierId);
        Map<Long, SupplierStatementVo.SupplierTotal> bySupplier = new LinkedHashMap<>();
        Map<String, SupplierStatementVo.CurrencyTotal> byCurrency = new LinkedHashMap<>();
        BigDecimal totalBase = BigDecimal.ZERO;
        int totalDocs = 0;
        int totalLines = 0;

        for (StatementLineVo line : lines) {
            BigDecimal amount = scale(line.getAmount());
            BigDecimal amountBase = scale(line.getAmountBase());
            boolean reversed = "2".equals(line.getStatus());
            if (reversed) {
                // 红冲是把同一张已过账单据的状态 1→2，不是新增一张负单。
                // 若把该行金额取负，等于在「原本 +100」上再扣 100，净额会双扣（实测 812→612）。
                // 正确口径：红冲单不计入应付，明细保留可追溯，金额置 0，所有汇总跳过该行。
                line.setAmount(BigDecimal.ZERO.setScale(2));
                line.setAmountBase(BigDecimal.ZERO.setScale(2));
                line.setStatusText("已红冲");
                continue;
            }
            line.setAmount(amount);
            line.setAmountBase(amountBase);
            line.setStatusText("已过账");

            totalBase = totalBase.add(amountBase);
            totalDocs++;
            totalLines += line.getLineCount() == null ? 0 : line.getLineCount().intValue();

            SupplierStatementVo.SupplierTotal st = bySupplier.computeIfAbsent(line.getSupplierId(), k -> {
                SupplierStatementVo.SupplierTotal t = new SupplierStatementVo.SupplierTotal();
                t.setSupplierId(line.getSupplierId());
                t.setSupplierName(line.getSupplierName());
                return t;
            });
            st.setTotalBase(st.getTotalBase().add(amountBase));
            st.setDocs(st.getDocs() + 1);

            String currency = line.getCurrency() == null ? "CNY" : line.getCurrency();
            SupplierStatementVo.CurrencyTotal ct = byCurrency.computeIfAbsent(currency, k -> {
                SupplierStatementVo.CurrencyTotal t = new SupplierStatementVo.CurrencyTotal();
                t.setCurrency(currency);
                return t;
            });
            ct.setTotalAmount(ct.getTotalAmount().add(amount));
            ct.setTotalBase(ct.getTotalBase().add(amountBase));
            ct.setDocs(ct.getDocs() + 1);
        }

        vo.setLines(lines);
        vo.setBySupplier(List.copyOf(bySupplier.values()));
        vo.setByCurrency(List.copyOf(byCurrency.values()));
        vo.setTotalBase(totalBase);
        vo.setTotalDocs(totalDocs);
        vo.setTotalLines(totalLines);
        return vo;
    }

    /** 导出明细行（与页面查询同源，保证导出与所见一致） */
    public List<StatementLineExportVo> exportRows(String month, Long supplierId) {
        return supplier(month, supplierId).getLines().stream().map(line -> {
            StatementLineExportVo row = new StatementLineExportVo();
            row.setReceiptNo(line.getReceiptNo());
            row.setReceiptDate(line.getReceiptDate());
            row.setSupplierName(line.getSupplierName());
            row.setOrderNo(line.getOrderNo());
            row.setCurrency(line.getCurrency());
            row.setExchangeRate(line.getExchangeRate());
            row.setAmount(line.getAmount());
            row.setAmountBase(line.getAmountBase());
            row.setStatusText(line.getStatusText());
            row.setReverseType(line.getReverseType());
            row.setLineCount(line.getLineCount());
            return row;
        }).toList();
    }

    /** 金额统一两位小数，避免 decimal 连乘后的长尾影响合计与展示 */
    private static BigDecimal scale(BigDecimal value) {
        return (value == null ? BigDecimal.ZERO : value).setScale(2, RoundingMode.HALF_UP);
    }
}
