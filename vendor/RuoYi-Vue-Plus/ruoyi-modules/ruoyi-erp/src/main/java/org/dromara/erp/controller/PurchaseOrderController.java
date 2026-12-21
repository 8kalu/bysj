package org.dromara.erp.controller;

import jakarta.servlet.http.HttpServletResponse;
import org.dromara.common.excel.utils.ExcelBuilder;
import org.dromara.erp.domain.vo.export.PoLineExportVo;
import org.dromara.erp.service.ErpExportService;

import cn.dev33.satoken.annotation.SaCheckPermission;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.domain.R;
import org.dromara.common.log.annotation.Log;
import org.dromara.common.log.enums.BusinessType;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.web.core.BaseController;
import org.dromara.erp.domain.PoOrder;
import org.dromara.erp.domain.PoOrderItem;
import org.dromara.erp.domain.bo.PoOrderSaveBo;
import org.dromara.erp.domain.vo.PoConfirmationVo;
import org.dromara.erp.domain.vo.PurchaseAmountVo;
import org.springframework.format.annotation.DateTimeFormat;
import org.dromara.erp.service.PurchaseOrderService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.time.YearMonth;
import java.util.List;

/**
 * 采购订单
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/po")
public class PurchaseOrderController extends BaseController {

    private final PurchaseOrderService purchaseOrderService;

    private final ErpExportService exportService;

    /**
     * 分页查询采购订单
     */
    @SaCheckPermission("erp:po:list")
    @GetMapping("/list")
    public R<PageResult<PoOrder>> list(@RequestParam(required = false) String orderNo,
                                       @RequestParam(required = false) Long supplierId,
                                       @RequestParam(required = false) String status,
                                       PageQuery pageQuery) {
        return R.ok(purchaseOrderService.queryPage(orderNo, supplierId, status, pageQuery));
    }

    /**
     * 已审核采购金额，按下单月汇总本位币。
     */
    @SaCheckPermission("erp:po:list")
    @GetMapping("/approved-amount")
    public R<PurchaseAmountVo> approvedAmount(
        @RequestParam(required = false) @DateTimeFormat(pattern = "uuuu-MM") YearMonth period) {
        return R.ok(purchaseOrderService.approvedAmount(period));
    }

    /**
     * 订单明细
     */
    @SaCheckPermission("erp:po:query")
    @GetMapping("/{id}/items")
    public R<List<PoOrderItem>> items(@PathVariable Long id) {
        return R.ok(purchaseOrderService.queryItems(id));
    }

    /**
     * 新建采购订单（草稿）
     */
    @SaCheckPermission("erp:po:add")
    @Log(title = "采购订单", businessType = BusinessType.INSERT)
    @PostMapping
    public R<Long> add(@Validated @RequestBody PoOrderSaveBo bo,
                       @RequestHeader(name = "Idempotency-Key", required = false)
                       @Pattern(regexp = "[a-f0-9]{64}") String requestId,
                       @RequestHeader(name = "X-ERP-Assistant-Session", required = false)
                       @Pattern(regexp = "[A-Za-z0-9_-]{1,64}") String sessionId) {
        return R.ok(purchaseOrderService.create(bo, requestId, sessionId));
    }

    @SaCheckPermission("erp:po:add")
    @GetMapping("/confirmations/{requestId}")
    public R<PoConfirmationVo> confirmation(@PathVariable @Pattern(regexp = "[a-f0-9]{64}") String requestId) {
        return R.ok(purchaseOrderService.findConfirmation(requestId));
    }

    /**
     * 审核订单（0 草稿 → 1 已审核）
     */
    @SaCheckPermission("erp:po:audit")
    @Log(title = "采购订单审核", businessType = BusinessType.UPDATE)
    @PostMapping("/audit/{id}")
    public R<Void> audit(@NotNull(message = "主键不能为空") @PathVariable Long id) {
        purchaseOrderService.audit(id);
        return R.ok();
    }

    /**
     * 关闭订单
     */
    @SaCheckPermission("erp:po:close")
    @Log(title = "采购订单关闭", businessType = BusinessType.UPDATE)
    @PostMapping("/close/{id}")
    public R<Void> close(@NotNull(message = "主键不能为空") @PathVariable Long id) {
        purchaseOrderService.close(id);
        return R.ok();
    }

    /**
     * 导出采购订单明细（Excel，一行一条明细）
     */
    @SaCheckPermission("erp:po:export")
    @Log(title = "采购订单导出", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(@RequestParam(required = false) String orderNo,
                       @RequestParam(required = false) String status,
                       HttpServletResponse response) {
        ExcelBuilder.of(exportService.poLines(orderNo, status), PoLineExportVo.class)
            .sheetName("采购订单明细")
            .toResponse(response);
    }
}