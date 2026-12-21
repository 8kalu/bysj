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
import org.dromara.erp.domain.vo.MdSupplierVo;
import org.dromara.erp.domain.bo.MdSupplierBo;
import org.dromara.erp.service.IMdSupplierService;
import org.dromara.common.core.domain.PageResult;

/**
 * 供应商主数据
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/supplier")
public class MdSupplierController extends BaseController {

    private final IMdSupplierService mdSupplierService;

    /**
     * 查询供应商主数据列表
     */
    @SaCheckPermission("erp:supplier:list")
    @GetMapping("/list")
    public R<PageResult<MdSupplierVo>> list(MdSupplierBo bo, PageQuery pageQuery) {
        return R.ok(mdSupplierService.queryPageList(bo, pageQuery));
    }

    /**
     * 导出供应商主数据列表
     */
    @SaCheckPermission("erp:supplier:export")
    @Log(title = "供应商主数据", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(MdSupplierBo bo, HttpServletResponse response) {
        List<MdSupplierVo> list = mdSupplierService.queryList(bo);
        ExcelBuilder.of(list, MdSupplierVo.class).sheetName("供应商主数据").toResponse(response);
    }

    /**
     * 获取供应商主数据详细信息
     *
     * @param id 主键
     */
    @SaCheckPermission("erp:supplier:query")
    @GetMapping("/{id}")
    public R<MdSupplierVo> getInfo(@NotNull(message = "主键不能为空")
                                     @PathVariable Long id) {
        return R.ok(mdSupplierService.queryById(id));
    }

    /**
     * 新增供应商主数据
     */
    @SaCheckPermission("erp:supplier:add")
    @Log(title = "供应商主数据", businessType = BusinessType.INSERT)
    @RepeatSubmit()
    @PostMapping()
    public R<Void> add(@Validated(AddGroup.class) @RequestBody MdSupplierBo bo) {
        return toAjax(mdSupplierService.insertByBo(bo));
    }

    /**
     * 修改供应商主数据
     */
    @SaCheckPermission("erp:supplier:edit")
    @Log(title = "供应商主数据", businessType = BusinessType.UPDATE)
    @RepeatSubmit()
    @PutMapping()
    public R<Void> edit(@Validated(EditGroup.class) @RequestBody MdSupplierBo bo) {
        return toAjax(mdSupplierService.updateByBo(bo));
    }



    /**
     * 删除供应商主数据
     *
     * @param ids 主键串
     */
    @SaCheckPermission("erp:supplier:remove")
    @Log(title = "供应商主数据", businessType = BusinessType.DELETE)
    @DeleteMapping("/{ids}")
    public R<Void> remove(@NotEmpty(message = "主键不能为空")
                          @PathVariable Long[] ids) {
        return toAjax(mdSupplierService.deleteWithValidByIds(List.of(ids), true));
    }
}
