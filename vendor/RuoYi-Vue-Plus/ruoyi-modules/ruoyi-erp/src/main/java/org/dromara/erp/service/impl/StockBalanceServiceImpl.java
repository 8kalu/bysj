package org.dromara.erp.service.impl;

import org.dromara.common.core.domain.PageResult;
import org.dromara.common.mybatis.core.page.PageQuery;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import org.dromara.common.mybatis.core.query.QueryBuilder;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.dromara.erp.domain.bo.StockBalanceBo;
import org.dromara.erp.domain.vo.StockBalanceVo;
import org.dromara.erp.domain.StockBalance;
import org.dromara.erp.mapper.StockBalanceMapper;
import org.dromara.erp.service.IStockBalanceService;

import java.util.List;

/**
 * 库存余额Service业务层处理
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@RequiredArgsConstructor
@Service
public class StockBalanceServiceImpl implements IStockBalanceService {

    private final StockBalanceMapper stockBalanceMapper;

    /**
     * 查询库存余额
     *
     * @param id 主键
     * @return 库存余额
     */
    @Override
    public StockBalanceVo queryById(Long id) {
        return stockBalanceMapper.selectVoById(id);
    }

    /**
     * 分页查询库存余额列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 库存余额分页列表
     */
    @Override
    public PageResult<StockBalanceVo> queryPageList(StockBalanceBo bo, PageQuery pageQuery) {
        LambdaQueryWrapper<StockBalance> lqw = buildQueryWrapper(bo);
        Page<StockBalanceVo> result = stockBalanceMapper.selectVoPage(pageQuery.build(), lqw);
        return PageResult.build(result.getRecords(), result.getTotal());
    }

    /**
     * 查询符合条件的库存余额列表
     *
     * @param bo 查询条件
     * @return 库存余额列表
     */
    @Override
    public List<StockBalanceVo> queryList(StockBalanceBo bo) {
        LambdaQueryWrapper<StockBalance> lqw = buildQueryWrapper(bo);
        return stockBalanceMapper.selectVoList(lqw);
    }


    private LambdaQueryWrapper<StockBalance> buildQueryWrapper(StockBalanceBo bo) {
        return QueryBuilder.lambda(StockBalance.class)
            .eqIfPresent(StockBalance::getItemId, bo.getItemId())
            .eqIfPresent(StockBalance::getWarehouseId, bo.getWarehouseId())
            .eqIfText(StockBalance::getBatchNo, bo.getBatchNo())
            .eqIfPresent(StockBalance::getQty, bo.getQty())
            .eqIfPresent(StockBalance::getLockedQty, bo.getLockedQty())
            .orderByAsc(StockBalance::getId)
            .build();
    }
}
