package org.dromara.erp.controller;

import cn.dev33.satoken.annotation.SaCheckPermission;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.R;
import org.dromara.common.core.exception.ServiceException;
import org.dromara.common.excel.utils.ExcelBuilder;
import org.dromara.common.log.annotation.Log;
import org.dromara.common.log.enums.BusinessType;
import org.dromara.common.web.core.BaseController;
import org.dromara.erp.domain.vo.SupplierStatementVo;
import org.dromara.erp.domain.vo.export.StatementLineExportVo;
import org.dromara.erp.service.ErpStatementService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.regex.Pattern;

/**
 * 供应商对账单（M2-01）。
 *
 * <p>只读聚合接口，不产生业务单据；口径见
 * docs/sdd/specs/M2-01-供应商对账单/spec.md。</p>
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/statement")
public class ErpStatementController extends BaseController {

    private static final Pattern MONTH = Pattern.compile("^\\d{4}-(0[1-9]|1[0-2])$");

    private final ErpStatementService statementService;

    /** 按供应商 + 自然月查询本期应付 */
    @SaCheckPermission("erp:statement:list")
    @GetMapping("/supplier")
    public R<SupplierStatementVo> supplier(@RequestParam String month,
                                           @RequestParam(required = false) Long supplierId) {
        checkMonth(month);
        return R.ok(statementService.supplier(month, supplierId));
    }

    /** 按当前筛选条件导出 Excel */
    @SaCheckPermission("erp:statement:export")
    @Log(title = "供应商对账单导出", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(@RequestParam String month,
                       @RequestParam(required = false) Long supplierId,
                       HttpServletResponse response) {
        checkMonth(month);
        ExcelBuilder.of(statementService.exportRows(month, supplierId), StatementLineExportVo.class)
            .sheetName("供应商对账单")
            .toResponse(response);
    }

    private static void checkMonth(String month) {
        if (month == null || !MONTH.matcher(month).matches()) {
            throw new ServiceException("月份格式必须为 yyyy-MM，例如 2026-10");
        }
    }
}
