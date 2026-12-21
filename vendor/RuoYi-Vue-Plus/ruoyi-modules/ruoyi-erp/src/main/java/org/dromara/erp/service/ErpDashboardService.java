package org.dromara.erp.service;

import lombok.RequiredArgsConstructor;
import org.dromara.erp.domain.vo.ErpDashboardVo;
import org.dromara.erp.mapper.ErpDashboardMapper;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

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

        vo.setPoStatus(toStatusMap(dashboardMapper.poStatusCount()));
        vo.setSoStatus(toStatusMap(dashboardMapper.soStatusCount()));

        vo.setReceiptDraft(orZero(dashboardMapper.receiptDraft()));
        vo.setShipmentDraft(orZero(dashboardMapper.shipmentDraft()));
        vo.setPoMonthAmount(orZero(dashboardMapper.poMonthAmount()));
        vo.setSoMonthAmount(orZero(dashboardMapper.soMonthAmount()));
        vo.setOverdueReceiptLines(orZero(dashboardMapper.overdueReceiptLines()));
        vo.setStockAlertCount(orZero(dashboardMapper.stockAlertCount()));
        vo.setStockAmount(orZero(dashboardMapper.stockAmount()));
        vo.setRecentPo(dashboardMapper.recentPo());
        vo.setRecentSo(dashboardMapper.recentSo());
        return vo;
    }

    /** 库存预警明细（看板点进去看具体是哪些物料） */
    public List<org.dromara.erp.domain.vo.StockAlertVo> stockAlerts() {
        return dashboardMapper.stockAlerts();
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
