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
import org.dromara.erp.domain.vo.MdCustomerVo;
import org.dromara.erp.domain.bo.MdCustomerBo;
import org.dromara.erp.service.IMdCustomerService;
import org.dromara.common.core.domain.PageResult;

/**
 * 客户主数据
 *
 * @author zhanghan
 * @date 2026-10-18 16:53:49
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/customer")
public class MdCustomerController extends BaseController {

    private final IMdCustomerService mdCustomerService;

    /**
     * 查询客户主数据列表
     */
    @SaCheckPermission("erp:customer:list")
    @GetMapping("/list")
    public R<PageResult<MdCustomerVo>> list(MdCustomerBo bo, PageQuery pageQuery) {
        return R.ok(mdCustomerService.queryPageList(bo, pageQuery));
    }

    /**
     * 导出客户主数据列表
     */
    @SaCheckPermission("erp:customer:export")
    @Log(title = "客户主数据", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    public void export(MdCustomerBo bo, HttpServletResponse response) {
        List<MdCustomerVo> list = mdCustomerService.queryList(bo);
        ExcelBuilder.of(list, MdCustomerVo.class).sheetName("客户主数据").toResponse(response);
    }

    /**
     * 获取客户主数据详细信息
     *
     * @param id 主键
     */
    @SaCheckPermission("erp:customer:query")
    @GetMapping("/{id}")
    public R<MdCustomerVo> getInfo(@NotNull(message = "主键不能为空")
                                     @PathVariable Long id) {
        return R.ok(mdCustomerService.queryById(id));
    }

    /**
     * 新增客户主数据
     */
    @SaCheckPermission("erp:customer:add")
    @Log(title = "客户主数据", businessType = BusinessType.INSERT)
    @RepeatSubmit()
    @PostMapping()
    public R<Void> add(@Validated(AddGroup.class) @RequestBody MdCustomerBo bo) {
        return toAjax(mdCustomerService.insertByBo(bo));
    }

    /**
     * 修改客户主数据
     */
    @SaCheckPermission("erp:customer:edit")
    @Log(title = "客户主数据", businessType = BusinessType.UPDATE)
    @RepeatSubmit()
    @PutMapping()
    public R<Void> edit(@Validated(EditGroup.class) @RequestBody MdCustomerBo bo) {
        return toAjax(mdCustomerService.updateByBo(bo));
    }



    /**
     * 删除客户主数据
     *
     * @param ids 主键串
     */
    @SaCheckPermission("erp:customer:remove")
    @Log(title = "客户主数据", businessType = BusinessType.DELETE)
    @DeleteMapping("/{ids}")
    public R<Void> remove(@NotEmpty(message = "主键不能为空")
                          @PathVariable Long[] ids) {
        return toAjax(mdCustomerService.deleteWithValidByIds(List.of(ids), true));
    }
}
