package org.dromara.erp.controller;

import cn.dev33.satoken.annotation.SaCheckPermission;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.R;
import org.dromara.common.web.core.BaseController;
import org.dromara.erp.domain.vo.ErpDashboardVo;
import org.dromara.erp.domain.vo.StockAlertVo;
import org.dromara.erp.service.ErpDashboardService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/**
 * 首页看板
 *
 * <p>汇总服务按各业务列表的权限查询。库存预警明细沿用库存查询权限。</p>
 *
 * @author erp
 */
@Validated
@RequiredArgsConstructor
@RestController
@RequestMapping("/erp/dashboard")
public class ErpDashboardController extends BaseController {

    private final ErpDashboardService dashboardService;

    @GetMapping("/summary")
    public R<ErpDashboardVo> summary() {
        return R.ok(dashboardService.summary());
    }

    /**
     * 库存预警明细
     */
    @SaCheckPermission("erp:stock:list")
    @GetMapping("/stock-alerts")
    public R<List<StockAlertVo>> stockAlerts() {
        return R.ok(dashboardService.stockAlerts());
    }
}
