package org.dromara.erp.controller;

import jakarta.servlet.http.HttpServletResponse;
import org.dromara.common.excel.utils.ExcelBuilder;
import org.dromara.erp.domain.vo.export.ReceiptLineExportVo;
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
import org.dromara.erp.domain.PoReceipt;
import org.dromara.erp.domain.PoReceiptItem;
import org.dromara.erp.domain.bo.ReceiptSaveBo;
import org.dromara.erp.domain.bo.UnorderedReceiptBo;
import org.dromara.erp.service.PurchaseReceiptService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 采购入库
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/receipt")
public class PurchaseReceiptController extends BaseController {

    private final PurchaseReceiptService purchaseReceiptService;

    private final ErpExportService exportService;

    @SaCheckPermission("erp:receipt:list")
    @GetMapping("/list")
    public R<PageResult<PoReceipt>> list(@RequestParam(required = false) String receiptNo,
                                         @RequestParam(required = false) Long orderId,
                                         @RequestParam(required = false) String status,
                                         PageQuery pageQuery) {
        return R.ok(purchaseReceiptService.queryPage(receiptNo, orderId, status, pageQuery));
    }

    @SaCheckPermission("erp:receipt:query")
    @GetMapping("/{id}/items")
    public R<List<PoReceiptItem>> items(@PathVariable Long id) {
        return R.ok(purchaseReceiptService.queryItems(id));
    }

    /**
     * 新建入库单（草稿，不动库存）
     */
    @SaCheckPermission("erp:receipt:add")
    @Log(title = "采购入库单", businessType = BusinessType.INSERT)
    @PostMapping
    public R<Long> add(@Validated @RequestBody ReceiptSaveBo bo) {
        return R.ok(purchaseReceiptService.create(bo));
    }

    /**
     * 无单入库（M2-04）：临时补货 / 样品 / 报损回补，不关联采购订单。
     * 权限复用 erp:receipt:add，不新增菜单点。
     */
    @SaCheckPermission("erp:receipt:add")
    @Log(title = "无单入库单", businessType = BusinessType.INSERT)
    @PostMapping("/unordered")
    public R<Long> addUnordered(@Validated @RequestBody UnorderedReceiptBo bo) {
        return R.ok(purchaseReceiptService.createUnordered(bo));
    }

    /**
     * 入库过账（核心事务：明细 + 已收数 + 订单状态 + 库存 + 流水）
     */
    @SaCheckPermission("erp:receipt:post")
    @Log(title = "采购入库过账", businessType = BusinessType.UPDATE)
    @PostMapping("/post/{id}")
    public R<Void> post(@NotNull(message = "主键不能为空") @PathVariable Long id) {
        purchaseReceiptService.post(id);
        return R.ok();
    }

    /**
     * 导出采购入库单明细（Excel，一行一条明细）
     */
    @SaCheckPermission("erp:receipt:export")
    @Log(title = "采购入库单导出", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(@RequestParam(required = false) String receiptNo,
                       @RequestParam(required = false) String status,
                       HttpServletResponse response) {
        ExcelBuilder.of(exportService.receiptLines(receiptNo, status), ReceiptLineExportVo.class)
            .sheetName("采购入库单明细")
            .toResponse(response);
    }

    /**
     * （采购入库单 已过账单据回退）
     */
    @SaCheckPermission("erp:receipt:reverse")
    @Log(title = "", businessType = BusinessType.UPDATE)
    @PostMapping("/reverse/{id}")
    public R<Void> reverse(@PathVariable Long id,
                           @RequestParam String reason,
                           @RequestParam String reverseType) {
        purchaseReceiptService.reverse(id, reason, reverseType);
        return R.ok();
    }
}