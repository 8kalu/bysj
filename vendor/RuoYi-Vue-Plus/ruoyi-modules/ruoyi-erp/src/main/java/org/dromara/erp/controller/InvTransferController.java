package org.dromara.erp.controller;

import cn.dev33.satoken.annotation.SaCheckPermission;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.domain.R;
import org.dromara.common.excel.utils.ExcelBuilder;
import org.dromara.common.log.annotation.Log;
import org.dromara.common.log.enums.BusinessType;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.web.core.BaseController;
import org.dromara.erp.domain.InvTransfer;
import org.dromara.erp.domain.InvTransferItem;
import org.dromara.erp.domain.bo.TransferSaveBo;
import org.dromara.erp.domain.vo.export.TransferLineExportVo;
import org.dromara.erp.service.InvTransferService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/**
 * 库存调拨（M2-05）。
 *
 * <p>口径见 docs/sdd/specs/M2-05-库存调拨/spec.md：草稿不动库存、
 * 过账两仓一进一出、红冲反向回退；不改动既有采购/销售接口。</p>
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/transfer")
public class InvTransferController extends BaseController {

    private final InvTransferService transferService;

    @SaCheckPermission("erp:transfer:list")
    @GetMapping("/list")
    public R<PageResult<InvTransfer>> list(@RequestParam(required = false) String transferNo,
                                          @RequestParam(required = false) Long fromWarehouseId,
                                          @RequestParam(required = false) Long toWarehouseId,
                                          @RequestParam(required = false) String status,
                                          PageQuery pageQuery) {
        return R.ok(transferService.queryPage(transferNo, fromWarehouseId, toWarehouseId, status, pageQuery));
    }

    @SaCheckPermission("erp:transfer:query")
    @GetMapping("/{id}/items")
    public R<List<InvTransferItem>> items(@PathVariable Long id) {
        return R.ok(transferService.queryItems(id));
    }

    /** 新建调拨单（草稿，不动库存） */
    @SaCheckPermission("erp:transfer:add")
    @Log(title = "库存调拨单", businessType = BusinessType.INSERT)
    @PostMapping
    public R<Long> add(@Validated @RequestBody TransferSaveBo bo) {
        return R.ok(transferService.create(bo));
    }

    /** 过账（源仓出 + 目标仓入，单事务） */
    @SaCheckPermission("erp:transfer:post")
    @Log(title = "库存调拨过账", businessType = BusinessType.UPDATE)
    @PostMapping("/post/{id}")
    public R<Void> post(@PathVariable Long id) {
        transferService.post(id);
        return R.ok();
    }

    /** 红冲（两仓反向回退，单事务） */
    @SaCheckPermission("erp:transfer:reverse")
    @Log(title = "库存调拨红冲", businessType = BusinessType.UPDATE)
    @PostMapping("/reverse/{id}")
    public R<Void> reverse(@PathVariable Long id,
                           @RequestParam String reason,
                           @RequestParam String reverseType) {
        transferService.reverse(id, reason, reverseType);
        return R.ok();
    }

    /** 按当前筛选条件导出明细 Excel */
    @SaCheckPermission("erp:transfer:export")
    @Log(title = "库存调拨导出", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(@RequestParam(required = false) String transferNo,
                       @RequestParam(required = false) Long fromWarehouseId,
                       @RequestParam(required = false) Long toWarehouseId,
                       @RequestParam(required = false) String status,
                       HttpServletResponse response) {
        ExcelBuilder.of(transferService.exportLines(transferNo, fromWarehouseId, toWarehouseId, status),
                TransferLineExportVo.class)
            .sheetName("库存调拨明细")
            .toResponse(response);
    }
}
