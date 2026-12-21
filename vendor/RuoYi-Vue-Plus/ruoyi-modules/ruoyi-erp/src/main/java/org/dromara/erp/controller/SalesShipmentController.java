package org.dromara.erp.controller;

import jakarta.servlet.http.HttpServletResponse;
import org.dromara.common.excel.utils.ExcelBuilder;
import org.dromara.erp.domain.vo.export.ShipmentLineExportVo;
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
import org.dromara.erp.domain.SoShipment;
import org.dromara.erp.domain.SoShipmentItem;
import org.dromara.erp.domain.bo.SoShipmentSaveBo;
import org.dromara.erp.domain.bo.UnorderedShipmentBo;
import org.dromara.erp.service.SalesShipmentService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 销售出库
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/shipment")
public class SalesShipmentController extends BaseController {

    private final SalesShipmentService salesShipmentService;

    private final ErpExportService exportService;

    @SaCheckPermission("erp:shipment:list")
    @GetMapping("/list")
    public R<PageResult<SoShipment>> list(@RequestParam(required = false) String shipmentNo,
                                          @RequestParam(required = false) Long orderId,
                                          @RequestParam(required = false) String status,
                                          PageQuery pageQuery) {
        return R.ok(salesShipmentService.queryPage(shipmentNo, orderId, status, pageQuery));
    }

    @SaCheckPermission("erp:shipment:query")
    @GetMapping("/{id}/items")
    public R<List<SoShipmentItem>> items(@PathVariable Long id) {
        return R.ok(salesShipmentService.queryItems(id));
    }

    /**
     * 新建出库单（草稿，不动库存）
     */
    @SaCheckPermission("erp:shipment:add")
    @Log(title = "销售出库单", businessType = BusinessType.INSERT)
    @PostMapping
    public R<Long> add(@Validated @RequestBody SoShipmentSaveBo bo) {
        return R.ok(salesShipmentService.create(bo));
    }

    /**
     * 无单出库（M2-04）：样品 / 补发 / 报损，不关联销售订单、不释放预留。
     * 权限复用 erp:shipment:add，不新增菜单点。
     */
    @SaCheckPermission("erp:shipment:add")
    @Log(title = "无单出库单", businessType = BusinessType.INSERT)
    @PostMapping("/unordered")
    public R<Long> addUnordered(@Validated @RequestBody UnorderedShipmentBo bo) {
        return R.ok(salesShipmentService.createUnordered(bo));
    }

    /**
     * 出库过账（释放预留 + 扣库存 + 回写已发数量 + 刷新订单状态）
     */
    @SaCheckPermission("erp:shipment:post")
    @Log(title = "销售出库过账", businessType = BusinessType.UPDATE)
    @PostMapping("/post/{id}")
    public R<Void> post(@NotNull(message = "主键不能为空") @PathVariable Long id) {
        salesShipmentService.post(id);
        return R.ok();
    }

    /**
     * 导出销售出库单明细（Excel，一行一条明细）
     */
    @SaCheckPermission("erp:shipment:export")
    @Log(title = "销售出库单导出", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(@RequestParam(required = false) String shipmentNo,
                       @RequestParam(required = false) String status,
                       HttpServletResponse response) {
        ExcelBuilder.of(exportService.shipmentLines(shipmentNo, status), ShipmentLineExportVo.class)
            .sheetName("销售出库单明细")
            .toResponse(response);
    }

    /**
     * （销售出库单 已过账单据回退）
     */
    @SaCheckPermission("erp:shipment:reverse")
    @Log(title = "", businessType = BusinessType.UPDATE)
    @PostMapping("/reverse/{id}")
    public R<Void> reverse(@PathVariable Long id,
                           @RequestParam String reason,
                           @RequestParam String reverseType) {
        salesShipmentService.reverse(id, reason, reverseType);
        return R.ok();
    }
}