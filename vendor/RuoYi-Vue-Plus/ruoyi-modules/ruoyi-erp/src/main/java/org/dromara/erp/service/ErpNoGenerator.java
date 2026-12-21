package org.dromara.erp.service;

import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import org.springframework.stereotype.Component;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

/**
 * 业务单号生成器
 *
 * <p>格式：前缀 + yyyyMMdd + 雪花ID后 8 位，例如 {@code PO2026101848291037}。</p>
 *
 * @author erp
 */
@Component
public class ErpNoGenerator {

    private static final DateTimeFormatter DAY = DateTimeFormatter.BASIC_ISO_DATE;

    public String orderNo() {
        return generate("PO");
    }

    public String receiptNo() {
        return generate("RC");
    }

    /** 销售订单号 */
    public String salesOrderNo() {
        return generate("SO");
    }

    /** 销售出库单号 */
    public String shipmentNo() {
        return generate("SH");
    }

    /** 库存调拨单号（M2-05） */
    public String transferNo() {
        return generate("TR");
    }

    private String generate(String prefix) {
        String day = LocalDate.now().format(DAY);
        String id = Long.toString(IdWorker.getId());
        return prefix + day + id.substring(id.length() - 8);
    }
}
