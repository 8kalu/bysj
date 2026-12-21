package org.dromara.erp.domain.vo;

import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 首页看板数据
 *
 * @author erp
 */
@Data
public class ErpDashboardVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /** 采购订单按状态计数：0草稿 1已审核 2部分入库 3全部入库 4关闭 */
    private Map<String, Long> poStatus = new LinkedHashMap<>();

    /** 销售订单按状态计数 */
    private Map<String, Long> soStatus = new LinkedHashMap<>();

    /** 待过账入库单 */
    private Long receiptDraft = 0L;

    /** 待过账出库单 */
    private Long shipmentDraft = 0L;

    /** 本月采购金额（CNY） */
    private BigDecimal poMonthAmount = BigDecimal.ZERO;

    /** 本月销售金额（CNY） */
    private BigDecimal soMonthAmount = BigDecimal.ZERO;

    /** 超期未收满明细行数 */
    private Long overdueReceiptLines = 0L;

    /** 库存预警 SKU 数 */
    private Long stockAlertCount = 0L;

    /** 库存总金额（按标准成本） */
    private BigDecimal stockAmount = BigDecimal.ZERO;

    /** 最近采购单 */
    private List<Map<String, Object>> recentPo = List.of();

    /** 最近销售单 */
    private List<Map<String, Object>> recentSo = List.of();
}
