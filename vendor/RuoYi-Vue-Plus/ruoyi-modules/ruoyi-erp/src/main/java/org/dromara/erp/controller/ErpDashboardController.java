package org.dromara.erp.controller;

import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.R;
import org.dromara.common.web.core.BaseController;
import org.dromara.erp.domain.vo.ErpDashboardVo;
import org.dromara.erp.service.ErpDashboardService;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 首页看板
 *
 * <p>只读统计接口，登录即可访问，不额外挂权限点——
 * 数据本身已经被各业务列表的数据权限挡住，这里只做聚合。</p>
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
    @GetMapping("/stock-alerts")
    public R<java.util.List<org.dromara.erp.domain.vo.StockAlertVo>> stockAlerts() {
        return R.ok(dashboardService.stockAlerts());
    }
}
