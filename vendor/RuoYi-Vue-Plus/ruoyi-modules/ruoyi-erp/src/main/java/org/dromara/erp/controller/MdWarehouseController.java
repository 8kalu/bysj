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
import org.dromara.erp.domain.vo.MdWarehouseVo;
import org.dromara.erp.domain.bo.MdWarehouseBo;
import org.dromara.erp.service.IMdWarehouseService;
import org.dromara.common.core.domain.PageResult;

/**
 * 仓库主数据
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/warehouse")
public class MdWarehouseController extends BaseController {

    private final IMdWarehouseService mdWarehouseService;

    /**
     * 查询仓库主数据列表
     */
    @SaCheckPermission("erp:warehouse:list")
    @GetMapping("/list")
    public R<PageResult<MdWarehouseVo>> list(MdWarehouseBo bo, PageQuery pageQuery) {
        return R.ok(mdWarehouseService.queryPageList(bo, pageQuery));
    }

    /**
     * 导出仓库主数据列表
     */
    @SaCheckPermission("erp:warehouse:export")
    @Log(title = "仓库主数据", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(MdWarehouseBo bo, HttpServletResponse response) {
        List<MdWarehouseVo> list = mdWarehouseService.queryList(bo);
        ExcelBuilder.of(list, MdWarehouseVo.class).sheetName("仓库主数据").toResponse(response);
    }

    /**
     * 获取仓库主数据详细信息
     *
     * @param id 主键
     */
    @SaCheckPermission("erp:warehouse:query")
    @GetMapping("/{id}")
    public R<MdWarehouseVo> getInfo(@NotNull(message = "主键不能为空")
                                     @PathVariable Long id) {
        return R.ok(mdWarehouseService.queryById(id));
    }

    /**
     * 新增仓库主数据
     */
    @SaCheckPermission("erp:warehouse:add")
    @Log(title = "仓库主数据", businessType = BusinessType.INSERT)
    @RepeatSubmit()
    @PostMapping()
    public R<Void> add(@Validated(AddGroup.class) @RequestBody MdWarehouseBo bo) {
        return toAjax(mdWarehouseService.insertByBo(bo));
    }

    /**
     * 修改仓库主数据
     */
    @SaCheckPermission("erp:warehouse:edit")
    @Log(title = "仓库主数据", businessType = BusinessType.UPDATE)
    @RepeatSubmit()
    @PutMapping()
    public R<Void> edit(@Validated(EditGroup.class) @RequestBody MdWarehouseBo bo) {
        return toAjax(mdWarehouseService.updateByBo(bo));
    }



    /**
     * 删除仓库主数据
     *
     * @param ids 主键串
     */
    @SaCheckPermission("erp:warehouse:remove")
    @Log(title = "仓库主数据", businessType = BusinessType.DELETE)
    @DeleteMapping("/{ids}")
    public R<Void> remove(@NotEmpty(message = "主键不能为空")
                          @PathVariable Long[] ids) {
        return toAjax(mdWarehouseService.deleteWithValidByIds(List.of(ids), true));
    }
}
