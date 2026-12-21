package org.dromara.erp.domain.vo;

import org.dromara.erp.domain.MdWarehouse;
import org.apache.fesod.sheet.annotation.ExcelIgnoreUnannotated;
import org.apache.fesod.sheet.annotation.ExcelProperty;
import org.dromara.common.excel.annotation.ExcelDictFormat;
import org.dromara.common.excel.convert.ExcelDictConvert;
import org.dromara.common.translation.annotation.Translation;
import org.dromara.common.translation.constant.TransConstant;
import io.github.linpeilie.annotations.AutoMapper;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.time.LocalDateTime;

/**
 * 仓库主数据视图对象 md_warehouse
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@ExcelIgnoreUnannotated
@AutoMapper(target = MdWarehouse.class)
public class MdWarehouseVo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @ExcelProperty(value = "主键")
    private Long id;

    /**
     * 仓库编码
     */
    @ExcelProperty(value = "仓库编码")
    private String warehouseCode;

    /**
     * 仓库名称
     */
    @ExcelProperty(value = "仓库名称")
    private String warehouseName;

    /**
     * 仓库类型（1国内仓 2海外仓 3在途仓）
     */
    @ExcelProperty(value = "仓库类型", converter = ExcelDictConvert.class)
    @ExcelDictFormat(readConverterExp = "1=国内仓,2=海外仓,3=在途仓")
    private String warehouseType;

    /**
     * 所在国家代码
     */
    @ExcelProperty(value = "所在国家代码")
    private String country;

    /**
     * 地址
     */
    @ExcelProperty(value = "地址")
    private String address;

    /**
     * 状态（0正常 1停用）
     */
    @ExcelProperty(value = "状态", converter = ExcelDictConvert.class)
    @ExcelDictFormat(readConverterExp = "0=正常,1=停用")
    private String status;

    /**
     * 备注
     */
    @ExcelProperty(value = "备注")
    private String remark;


}
