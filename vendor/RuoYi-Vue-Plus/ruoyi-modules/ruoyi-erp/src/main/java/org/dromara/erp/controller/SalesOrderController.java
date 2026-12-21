package org.dromara.erp.controller;

import jakarta.servlet.http.HttpServletResponse;
import org.dromara.common.excel.utils.ExcelBuilder;
import org.dromara.erp.domain.vo.export.SoLineExportVo;
import org.dromara.erp.service.ErpExportService;

import cn.dev33.satoken.annotation.SaCheckPermission;
import jakarta.validation.constraints.NotNull;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.domain.R;
import org.dromara.common.log.annotation.Log;
import org.dromara.common.log.enums.BusinessType;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.web.core.BaseController;
import org.dromara.erp.domain.SoOrder;
import org.dromara.erp.domain.SoOrderItem;
import org.dromara.erp.domain.bo.SoOrderSaveBo;
import org.dromara.erp.service.SalesOrderService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 销售订单
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/so")
public class SalesOrderController extends BaseController {

    private final SalesOrderService salesOrderService;

    private final ErpExportService exportService;

    /**
     * 分页查询销售订单
     */
    @SaCheckPermission("erp:so:list")
    @GetMapping("/list")
    public R<PageResult<SoOrder>> list(@RequestParam(required = false) String orderNo,
                                       @RequestParam(required = false) Long customerId,
                                       @RequestParam(required = false) String status,
                                       PageQuery pageQuery) {
        return R.ok(salesOrderService.queryPage(orderNo, customerId, status, pageQuery));
    }

    /**
     * 订单明细
     */
    @SaCheckPermission("erp:so:query")
    @GetMapping("/{id}/items")
    public R<List<SoOrderItem>> items(@PathVariable Long id) {
        return R.ok(salesOrderService.queryItems(id));
    }

    /**
     * 新建销售订单（草稿）
     */
    @SaCheckPermission("erp:so:add")
    @Log(title = "销售订单", businessType = BusinessType.INSERT)
    @PostMapping
    public R<Long> add(@Validated @RequestBody SoOrderSaveBo bo) {
        return R.ok(salesOrderService.create(bo));
    }

    /**
     * 审核订单（占库存）
     */
    @SaCheckPermission("erp:so:audit")
    @Log(title = "销售订单审核", businessType = BusinessType.UPDATE)
    @PostMapping("/audit/{id}")
    public R<Void> audit(@NotNull(message = "主键不能为空") @PathVariable Long id) {
        salesOrderService.audit(id);
        return R.ok();
    }

    /**
     * 关闭订单（释放预留）
     */
    @SaCheckPermission("erp:so:close")
    @Log(title = "销售订单关闭", businessType = BusinessType.UPDATE)
    @PostMapping("/close/{id}")
    public R<Void> close(@NotNull(message = "主键不能为空") @PathVariable Long id) {
        salesOrderService.close(id);
        return R.ok();
    }

    /**
     * 导出销售订单明细（Excel，一行一条明细）
     */
    @SaCheckPermission("erp:so:export")
    @Log(title = "销售订单导出", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(@RequestParam(required = false) String orderNo,
                       @RequestParam(required = false) String status,
                       HttpServletResponse response) {
        ExcelBuilder.of(exportService.soLines(orderNo, status), SoLineExportVo.class)
            .sheetName("销售订单明细")
            .toResponse(response);
    }
}