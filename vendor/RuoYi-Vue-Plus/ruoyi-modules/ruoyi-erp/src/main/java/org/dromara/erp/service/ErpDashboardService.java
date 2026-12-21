package org.dromara.erp.service;

import cn.dev33.satoken.stp.StpUtil;
import lombok.RequiredArgsConstructor;
import org.dromara.common.mybatis.core.domain.DataPermissionAccess;
import org.dromara.common.mybatis.helper.DataPermissionHelper;
import org.dromara.erp.domain.vo.ErpDashboardVo;
import org.dromara.erp.domain.vo.StockAlertVo;
import org.dromara.erp.mapper.ErpDashboardMapper;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 首页看板服务
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class ErpDashboardService {

    private final ErpDashboardMapper dashboardMapper;

    public ErpDashboardVo summary() {
        ErpDashboardVo vo = new ErpDashboardVo();

        vo.setPoStatus(toStatusMap(List.of()));
        vo.setSoStatus(toStatusMap(List.of()));
        withListPermission("erp:po:list", () -> {
            vo.setPoStatus(toStatusMap(dashboardMapper.poStatusCount()));
            vo.setPoMonthAmount(orZero(dashboardMapper.poMonthAmount()));
            vo.setOverdueReceiptLines(orZero(dashboardMapper.overdueReceiptLines()));
            vo.setRecentPo(dashboardMapper.recentPo());
        });
        withListPermission("erp:so:list", () -> {
            vo.setSoStatus(toStatusMap(dashboardMapper.soStatusCount()));
            vo.setSoMonthAmount(orZero(dashboardMapper.soMonthAmount()));
            vo.setRecentSo(dashboardMapper.recentSo());
        });
        withListPermission("erp:receipt:list", () -> vo.setReceiptDraft(orZero(dashboardMapper.receiptDraft())));
        withListPermission("erp:shipment:list", () -> vo.setShipmentDraft(orZero(dashboardMapper.shipmentDraft())));
        if (StpUtil.hasPermission("erp:stock:list")) {
            vo.setStockAlertCount(orZero(dashboardMapper.stockAlertCount()));
            vo.setStockAmount(orZero(dashboardMapper.stockAmount()));
        }
        return vo;
    }

    public List<StockAlertVo> stockAlerts() {
        return dashboardMapper.stockAlerts();
    }

    /** 在同一个看板请求中按各列表接口的授权角色计算行级数据范围。 */
    private static void withListPermission(String permission, Runnable load) {
        if (!StpUtil.hasPermission(permission)) {
            return;
        }
        DataPermissionAccess previous = DataPermissionHelper.getAccess();
        DataPermissionHelper.setAccess(new DataPermissionAccess(Set.of(permission), Set.of()));
        try {
            load.run();
        } finally {
            DataPermissionHelper.setAccess(previous);
        }
    }

    /** 把 [{status, cnt}] 摊平成 {status: cnt}，缺省状态补 0，前端不用判空 */
    private static Map<String, Long> toStatusMap(List<Map<String, Object>> rows) {
        Map<String, Long> map = new LinkedHashMap<>();
        for (String code : new String[]{"0", "1", "2", "3", "4"}) {
            map.put(code, 0L);
        }
        if (rows != null) {
            for (Map<String, Object> row : rows) {
                Object status = row.get("status");
                Object cnt = row.get("cnt");
                if (status != null && cnt instanceof Number number) {
                    map.put(String.valueOf(status), number.longValue());
                }
            }
        }
        return map;
    }

    private static Long orZero(Long v) {
        return v == null ? 0L : v;
    }

    private static BigDecimal orZero(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }
}
