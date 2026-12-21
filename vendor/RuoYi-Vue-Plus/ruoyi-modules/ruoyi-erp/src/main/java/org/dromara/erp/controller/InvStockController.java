package org.dromara.erp.controller;

import cn.dev33.satoken.annotation.SaCheckPermission;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.domain.R;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.web.core.BaseController;
import org.dromara.erp.domain.InvStock;
import org.dromara.erp.domain.InvStockLog;
import org.dromara.erp.mapper.InvStockMapper;
import org.dromara.erp.service.InvStockService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

/**
 * 库存查询
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/stock")
public class InvStockController extends BaseController {

    private final InvStockMapper invStockMapper;
    private final InvStockService invStockService;

    /**
     * 库存余额
     */
    @SaCheckPermission("erp:stock:list")
    @GetMapping("/list")
    public R<PageResult<InvStock>> list(@RequestParam(required = false) Long itemId,
                                        @RequestParam(required = false) Long warehouseId,
                                        PageQuery pageQuery) {
        LambdaQueryWrapper<InvStock> lqw = Wrappers.lambdaQuery();
        lqw.eq(itemId != null, InvStock::getItemId, itemId);
        lqw.eq(warehouseId != null, InvStock::getWarehouseId, warehouseId);
        lqw.orderByDesc(InvStock::getUpdateTime);
        Page<InvStock> page = invStockMapper.selectPage(pageQuery.build(), lqw);
        return R.ok(PageResult.build(page.getRecords(), page.getTotal()));
    }

    /**
     * 库存流水（按数据权限过滤）
     */
    @SaCheckPermission("erp:stock:log")
    @GetMapping("/log/list")
    public R<PageResult<InvStockLog>> logList(@RequestParam(required = false) Long itemId,
                                              @RequestParam(required = false) Long warehouseId,
                                              @RequestParam(required = false) String bizType,
                                              @RequestParam(required = false) String bizNo,
                                              @RequestParam(required = false) String beginTime,
                                              @RequestParam(required = false) String endTime,
                                              PageQuery pageQuery) {
        return R.ok(invStockService.queryLogPage(itemId, warehouseId, bizType, bizNo, beginTime, endTime, pageQuery));
    }

    /**
     * 库存对账：余额与流水汇总不一致的记录数（应为 0）
     */
    @SaCheckPermission("erp:stock:list")
    @GetMapping("/check")
    public R<Integer> check() {
        return R.ok(invStockService.countMismatch());
    }
}
