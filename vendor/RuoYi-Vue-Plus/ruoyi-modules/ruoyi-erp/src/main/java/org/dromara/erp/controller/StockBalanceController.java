package org.dromara.erp.controller;

import java.util.List;

import lombok.RequiredArgsConstructor;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.constraints.*;
import cn.dev33.satoken.annotation.SaCheckPermission;
import org.springframework.web.bind.annotation.*;
import org.springframework.validation.annotation.Validated;
import org.dromara.common.redis.annotation.RepeatSubmit;
import org.dromara.common.log.annotation.Log;
import org.dromara.common.web.core.BaseController;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.core.domain.R;
import org.dromara.common.core.validate.AddGroup;
import org.dromara.common.core.validate.EditGroup;
import org.dromara.common.log.enums.BusinessType;
import org.dromara.common.excel.utils.ExcelBuilder;
import org.dromara.erp.domain.vo.StockBalanceVo;
import org.dromara.erp.domain.bo.StockBalanceBo;
import org.dromara.erp.service.IStockBalanceService;
import org.dromara.common.core.domain.PageResult;

/**
 * 库存余额
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/stockBalance")
public class StockBalanceController extends BaseController {

    private final IStockBalanceService stockBalanceService;

    /**
     * 查询库存余额列表
     */
    @SaCheckPermission("erp:stockBalance:list")
    @GetMapping("/list")
    public R<PageResult<StockBalanceVo>> list(StockBalanceBo bo, PageQuery pageQuery) {
        return R.ok(stockBalanceService.queryPageList(bo, pageQuery));
    }

    /**
     * 导出库存余额列表
     */
    @SaCheckPermission("erp:stockBalance:export")
    @Log(title = "库存余额", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(StockBalanceBo bo, HttpServletResponse response) {
        List<StockBalanceVo> list = stockBalanceService.queryList(bo);
        ExcelBuilder.of(list, StockBalanceVo.class).sheetName("库存余额").toResponse(response);
    }

    /**
     * 获取库存余额详细信息
     *
     * @param id 主键
     */
    @SaCheckPermission("erp:stockBalance:query")
    @GetMapping("/{id}")
    public R<StockBalanceVo> getInfo(@NotNull(message = "主键不能为空")
                                     @PathVariable Long id) {
        return R.ok(stockBalanceService.queryById(id));
    }

    /**
     * 新增库存余额
     */
    @SaCheckPermission("erp:stockBalance:add")
    @Log(title = "库存余额", businessType = BusinessType.INSERT)
    @RepeatSubmit()
    @PostMapping()
    public R<Void> add(@Validated(AddGroup.class) @RequestBody StockBalanceBo bo) {
        return toAjax(stockBalanceService.insertByBo(bo));
    }

    /**
     * 修改库存余额
     */
    @SaCheckPermission("erp:stockBalance:edit")
    @Log(title = "库存余额", businessType = BusinessType.UPDATE)
    @RepeatSubmit()
    @PutMapping()
    public R<Void> edit(@Validated(EditGroup.class) @RequestBody StockBalanceBo bo) {
        return toAjax(stockBalanceService.updateByBo(bo));
    }



    /**
     * 删除库存余额
     *
     * @param ids 主键串
     */
    @SaCheckPermission("erp:stockBalance:remove")
    @Log(title = "库存余额", businessType = BusinessType.DELETE)
    @DeleteMapping("/{ids}")
    public R<Void> remove(@NotEmpty(message = "主键不能为空")
                          @PathVariable Long[] ids) {
        return toAjax(stockBalanceService.deleteWithValidByIds(List.of(ids), true));
    }
}
