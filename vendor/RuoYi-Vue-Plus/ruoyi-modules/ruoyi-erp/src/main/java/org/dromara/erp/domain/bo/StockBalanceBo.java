package org.dromara.erp.domain.bo;

import org.dromara.erp.domain.StockBalance;
import org.dromara.common.core.validate.AddGroup;
import org.dromara.common.core.validate.EditGroup;
import io.github.linpeilie.annotations.AutoMapper;
import java.io.Serial;
import java.io.Serializable;
import lombok.Data;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

/**
 * 库存余额业务对象 inv_stock
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Data
@AutoMapper(target = StockBalance.class, reverseConvertGenerate = false)
public class StockBalanceBo implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 主键
     */
    @NotNull(message = "主键不能为空", groups = { EditGroup.class })
    private Long id;

    /**
     * 物料ID
     */
    @NotNull(message = "物料ID不能为空", groups = { AddGroup.class, EditGroup.class })
    private Long itemId;

    /**
     * 仓库ID
     */
    @NotNull(message = "仓库ID不能为空", groups = { AddGroup.class, EditGroup.class })
    private Long warehouseId;

    /**
     * 批次号
     */
    @NotBlank(message = "批次号不能为空", groups = { AddGroup.class, EditGroup.class })
    private String batchNo;

    /**
     * 现有数量
     */
    @NotNull(message = "现有数量不能为空", groups = { AddGroup.class, EditGroup.class })
    private BigDecimal qty;

    /**
     * 锁定数量
     */
    @NotNull(message = "锁定数量不能为空", groups = { AddGroup.class, EditGroup.class })
    private BigDecimal lockedQty;


}
