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
import org.dromara.erp.domain.vo.MdItemVo;
import org.dromara.erp.domain.bo.MdItemBo;
import org.dromara.erp.service.IMdItemService;
import org.dromara.common.core.domain.PageResult;

/**
 * 物料主数据
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/item")
public class MdItemController extends BaseController {

    private final IMdItemService mdItemService;

    /**
     * 查询物料主数据列表
     */
    @SaCheckPermission("erp:item:list")
    @GetMapping("/list")
    public R<PageResult<MdItemVo>> list(MdItemBo bo, PageQuery pageQuery) {
        return R.ok(mdItemService.queryPageList(bo, pageQuery));
    }

    /**
     * 导出物料主数据列表
     */
    @SaCheckPermission("erp:item:export")
    @Log(title = "物料主数据", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(MdItemBo bo, HttpServletResponse response) {
        List<MdItemVo> list = mdItemService.queryList(bo);
        ExcelBuilder.of(list, MdItemVo.class).sheetName("物料主数据").toResponse(response);
    }

    /**
     * 获取物料主数据详细信息
     *
     * @param id 主键
     */
    @SaCheckPermission("erp:item:query")
    @GetMapping("/{id}")
    public R<MdItemVo> getInfo(@NotNull(message = "主键不能为空")
                                     @PathVariable Long id) {
        return R.ok(mdItemService.queryById(id));
    }

    /**
     * 新增物料主数据
     */
    @SaCheckPermission("erp:item:add")
    @Log(title = "物料主数据", businessType = BusinessType.INSERT)
    @RepeatSubmit()
    @PostMapping()
    public R<Void> add(@Validated(AddGroup.class) @RequestBody MdItemBo bo) {
        return toAjax(mdItemService.insertByBo(bo));
    }

    /**
     * 修改物料主数据
     */
    @SaCheckPermission("erp:item:edit")
    @Log(title = "物料主数据", businessType = BusinessType.UPDATE)
    @RepeatSubmit()
    @PutMapping()
    public R<Void> edit(@Validated(EditGroup.class) @RequestBody MdItemBo bo) {
        return toAjax(mdItemService.updateByBo(bo));
    }



    /**
     * 删除物料主数据
     *
     * @param ids 主键串
     */
    @SaCheckPermission("erp:item:remove")
    @Log(title = "物料主数据", businessType = BusinessType.DELETE)
    @DeleteMapping("/{ids}")
    public R<Void> remove(@NotEmpty(message = "主键不能为空")
                          @PathVariable Long[] ids) {
        return toAjax(mdItemService.deleteWithValidByIds(List.of(ids), true));
    }
}
