package org.dromara.erp.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.exception.ServiceException;
import org.dromara.common.core.utils.StringUtils;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.erp.domain.InvStock;
import org.dromara.erp.domain.InvStockLog;
import org.dromara.erp.domain.enums.StockBizType;
import org.dromara.erp.mapper.InvStockLogMapper;
import org.dromara.erp.mapper.InvStockMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;

/**
 * 库存服务
 *
 * <p><b>库存变动的唯一入口。</b>两条铁律：</p>
 * <ol>
 *   <li>物理库存不是"改一个数字"，而是"记一笔流水"——余额只是流水的汇总</li>
 *   <li>锁定库存（预留）也是同样逻辑，与物理库存分开记：
 *      销售订单审核时锁定，出库过账时释放</li>
 * </ol>
 *
 * <p>不变式：{@code 0 ≤ lockedQty ≤ qty}，{@code available = qty - lockedQty ≥ 0}。</p>
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class InvStockService {

    private static final String DEFAULT_BATCH = "-";

    private final InvStockMapper stockMapper;
    private final InvStockLogMapper stockLogMapper;

    /**
     * 变更物理库存并写入流水。
     *
     * @param delta 变动量（正数入库、负数出库）
     */
    @Transactional(rollbackFor = Exception.class)
    public void change(Long itemId, Long warehouseId, String batchNo, StockBizType bizType,
                       String bizNo, BigDecimal delta, Long operatorId) {
        change(itemId, warehouseId, batchNo, bizType, bizNo, delta, operatorId, null);
    }

    /**
     * 变更物理库存并写入流水，同时记录本次变动单价（成本预留，D22）。
     */
    @Transactional(rollbackFor = Exception.class)
    public void change(Long itemId, Long warehouseId, String batchNo, StockBizType bizType,
                       String bizNo, BigDecimal delta, Long operatorId, BigDecimal unitCost) {
        if (itemId == null || warehouseId == null) {
            throw new ServiceException("物料和仓库不能为空");
        }
        if (delta == null || delta.signum() == 0) {
            throw new ServiceException("库存变动数量不能为 0");
        }
        String batch = StringUtils.isBlank(batchNo) ? DEFAULT_BATCH : batchNo;

        InvStock stock = stockMapper.selectForUpdate(itemId, warehouseId, batch);
        if (stock == null) {
            if (delta.signum() < 0) {
                throw new ServiceException("库存不足：物料ID=" + itemId);
            }
            stock = new InvStock();
            stock.setItemId(itemId);
            stock.setWarehouseId(warehouseId);
            stock.setBatchNo(batch);
            stock.setQty(delta);
            stock.setLockedQty(BigDecimal.ZERO);
            stockMapper.insert(stock);
            writeLog(itemId, warehouseId, batch, bizType, bizNo,
                delta, BigDecimal.ZERO, BigDecimal.ZERO, delta, BigDecimal.ZERO, operatorId, unitCost);
            return;
        }

        BigDecimal before = nz(stock.getQty());
        BigDecimal lockedBefore = nz(stock.getLockedQty());
        BigDecimal after = before.add(delta);
        if (after.signum() < 0) {
            throw new ServiceException("库存不足：物料ID=" + itemId + "，当前 " + before + "，需出库 " + delta.negate());
        }
        if (after.compareTo(lockedBefore) < 0) {
            throw new ServiceException("库存不足：出库后数量 " + after + " 小于已锁定 " + lockedBefore);
        }
        stock.setQty(after);
        stockMapper.updateById(stock);
        writeLog(itemId, warehouseId, batch, bizType, bizNo,
            delta, BigDecimal.ZERO, before, after, lockedBefore, operatorId, unitCost);
    }

    /**
     * 锁定库存（销售订单审核时调用）。
     *
     * <p>不动物理库存，只增加锁定量，因此不改 {@code qty}。</p>
     */
    @Transactional(rollbackFor = Exception.class)
    public void reserve(Long itemId, Long warehouseId, BigDecimal qty, String bizNo, Long operatorId) {
        if (qty == null || qty.signum() <= 0) {
            throw new ServiceException("锁定数量必须大于 0");
        }
        InvStock stock = lockStock(itemId, warehouseId);
        BigDecimal current = nz(stock.getQty());
        BigDecimal locked = nz(stock.getLockedQty());
        BigDecimal available = current.subtract(locked);

        if (available.compareTo(qty) < 0) {
            throw new ServiceException(
                "可用库存不足：物料ID=" + itemId + "，可用 " + available + "，需锁定 " + qty);
        }

        stock.setLockedQty(locked.add(qty));
        stockMapper.updateById(stock);
        writeLog(itemId, warehouseId, DEFAULT_BATCH, StockBizType.SALE_RESERVE, bizNo,
            BigDecimal.ZERO, qty, current, current, locked, operatorId, null);
    }

    /**
     * 释放锁定（出库过账、订单关闭时调用）。
     */
    @Transactional(rollbackFor = Exception.class)
    public void release(Long itemId, Long warehouseId, BigDecimal qty, String bizNo, Long operatorId) {
        if (qty == null || qty.signum() <= 0) {
            throw new ServiceException("释放数量必须大于 0");
        }
        InvStock stock = lockStock(itemId, warehouseId);
        BigDecimal locked = nz(stock.getLockedQty());
        if (locked.compareTo(qty) < 0) {
            throw new ServiceException(
                "释放数量超过锁定量：物料ID=" + itemId + "，锁定 " + locked + "，需释放 " + qty);
        }
        BigDecimal current = nz(stock.getQty());
        stock.setLockedQty(locked.subtract(qty));
        stockMapper.updateById(stock);
        writeLog(itemId, warehouseId, DEFAULT_BATCH, StockBizType.SALE_RELEASE, bizNo,
            BigDecimal.ZERO, qty.negate(), current, current, locked, operatorId, null);
    }

    /**
     * 出库：先释放锁定，再扣减物理库存（同一事务）。
     */
    @Transactional(rollbackFor = Exception.class)
    public void shipOut(Long itemId, Long warehouseId, BigDecimal qty, String bizNo, Long operatorId) {
        release(itemId, warehouseId, qty, bizNo, operatorId);
        change(itemId, warehouseId, null, StockBizType.SALE_OUT, bizNo, qty.negate(), operatorId);
    }

    /**
     * 库存对账：余额与流水汇总不一致的记录数
     */
    public int countMismatch() {
        return stockMapper.countMismatch();
    }

    /**
     * 库存流水分页查询。
     *
     * <p>流水是「谁操作的」审计记录，按创建部门 / 创建人做行级过滤；
     * 而库存余额 {@code inv_stock} 是公司共享资产，<b>不做</b>部门过滤，
     * 否则会出现"看不见自己仓库的货"。若将来要按仓授权，
     * 应给 {@code md_warehouse} 增加管理部门并在此处按仓库过滤。</p>
     */
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public PageResult<InvStockLog> queryLogPage(Long itemId, Long warehouseId, String bizType,
                                                String bizNo, String beginTime, String endTime,
                                                PageQuery pageQuery) {
        LambdaQueryWrapper<InvStockLog> lqw = Wrappers.lambdaQuery();
        lqw.eq(itemId != null, InvStockLog::getItemId, itemId);
        lqw.eq(warehouseId != null, InvStockLog::getWarehouseId, warehouseId);
        lqw.eq(StringUtils.isNotBlank(bizType), InvStockLog::getBizType, bizType);
        lqw.eq(StringUtils.isNotBlank(bizNo), InvStockLog::getBizNo, bizNo);
        // 用 date() 比较，避免 create_time 是 datetime 时的边界问题
        lqw.apply(StringUtils.isNotBlank(beginTime), "date(create_time) >= {0}", beginTime);
        lqw.apply(StringUtils.isNotBlank(endTime), "date(create_time) <= {0}", endTime);
        lqw.orderByDesc(InvStockLog::getCreateTime);
        Page<InvStockLog> page = stockLogMapper.selectPage(pageQuery.build(), lqw);
        return PageResult.build(page.getRecords(), page.getTotal());
    }

    // ---------------------------------------------------------------- 内部

    private InvStock lockStock(Long itemId, Long warehouseId) {
        if (itemId == null || warehouseId == null) {
            throw new ServiceException("物料和仓库不能为空");
        }
        InvStock stock = stockMapper.selectForUpdate(itemId, warehouseId, DEFAULT_BATCH);
        if (stock == null) {
            throw new ServiceException("库存记录不存在：物料ID=" + itemId + "，仓库ID=" + warehouseId);
        }
        return stock;
    }

    private void writeLog(Long itemId, Long warehouseId, String batchNo, StockBizType bizType,
                          String bizNo, BigDecimal changeQty, BigDecimal changeLocked,
                          BigDecimal beforeQty, BigDecimal afterQty, BigDecimal beforeLocked,
                          Long operatorId, BigDecimal unitCost) {
        InvStockLog log = new InvStockLog();
        log.setItemId(itemId);
        log.setWarehouseId(warehouseId);
        log.setBatchNo(batchNo);
        log.setBizType(bizType.getCode());
        log.setBizNo(bizNo);
        log.setChangeQty(changeQty);
        if (unitCost != null) {
            log.setUnitCost(unitCost);
            log.setAmount(unitCost.multiply(changeQty.abs()));
        }
        log.setChangeLocked(changeLocked);
        log.setBeforeQty(beforeQty);
        log.setAfterQty(afterQty);
        log.setBeforeLocked(beforeLocked);
        log.setOperatorId(operatorId);
        stockLogMapper.insert(log);
    }

    private static BigDecimal nz(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }
}
