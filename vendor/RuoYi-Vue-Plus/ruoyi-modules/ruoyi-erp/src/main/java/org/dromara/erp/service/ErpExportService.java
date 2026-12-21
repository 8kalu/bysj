package org.dromara.erp.service;

import lombok.RequiredArgsConstructor;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.erp.domain.vo.export.PoLineExportVo;
import org.dromara.erp.domain.vo.export.ReceiptLineExportVo;
import org.dromara.erp.domain.vo.export.ShipmentLineExportVo;
import org.dromara.erp.domain.vo.export.SoLineExportVo;
import org.dromara.erp.mapper.ErpExportMapper;
import org.springframework.stereotype.Service;

import java.util.List;

/**
 * 单据明细导出。
 *
 * <p>导出必须和列表看到的数据一致，所以这里同样挂
 * {@code @DataPermission}，按创建部门/创建人过滤，
 * 否则受限账号能导出全公司的单据。</p>
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class ErpExportService {

    /** 单次导出上限，防止误操作把内存拉爆 */
    private static final int MAX_ROWS = 50000;

    private final ErpExportMapper exportMapper;

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public List<PoLineExportVo> poLines(String orderNo, String status) {
        return cap(exportMapper.exportPoLines(orderNo, status));
    }

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public List<ReceiptLineExportVo> receiptLines(String receiptNo, String status) {
        return cap(exportMapper.exportReceiptLines(receiptNo, status));
    }

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public List<SoLineExportVo> soLines(String orderNo, String status) {
        return cap(exportMapper.exportSoLines(orderNo, status));
    }

    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public List<ShipmentLineExportVo> shipmentLines(String shipmentNo, String status) {
        return cap(exportMapper.exportShipmentLines(shipmentNo, status));
    }

    private static <T> List<T> cap(List<T> list) {
        if (list == null) {
            return List.of();
        }
        return list.size() > MAX_ROWS ? list.subList(0, MAX_ROWS) : list;
    }
}
