package org.dromara.erp.service.impl;

import cn.hutool.core.util.ObjectUtil;
import org.dromara.common.core.utils.MapstructUtils;
import org.dromara.common.core.utils.StringUtils;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.mybatis.core.page.PageQuery;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import org.dromara.common.mybatis.core.query.QueryBuilder;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.dromara.erp.domain.bo.StockBalanceBo;
import org.dromara.erp.domain.vo.StockBalanceVo;
import org.dromara.erp.domain.StockBalance;
import org.dromara.erp.mapper.StockBalanceMapper;
import org.dromara.erp.service.IStockBalanceService;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Collection;

/**
 * 库存余额Service业务层处理
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Slf4j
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

    /**
     * 新增库存余额
     *
     * @param bo 库存余额
     * @return 是否新增成功
     */
    @Override
    public Boolean insertByBo(StockBalanceBo bo) {
        StockBalance add = MapstructUtils.convert(bo, StockBalance.class);
        validEntityBeforeSave(add);
        boolean flag = stockBalanceMapper.insert(add) > 0;
        if (flag) {
            bo.setId(add.getId());
        }
        return flag;
    }

    /**
     * 修改库存余额
     *
     * @param bo 库存余额
     * @return 是否修改成功
     */
    @Override
    public Boolean updateByBo(StockBalanceBo bo) {
        StockBalance update = MapstructUtils.convert(bo, StockBalance.class);
        validEntityBeforeSave(update);
        return stockBalanceMapper.updateById(update) > 0;
    }



    /**
     * 保存前的数据校验
     */
    private void validEntityBeforeSave(StockBalance entity) {
        // 可在此扩展通用业务校验
    }


    /**
     * 校验并批量删除库存余额信息
     *
     * @param ids     待删除的主键集合
     * @param isValid 是否进行有效性校验
     * @return 是否删除成功
     */
    @Override
    public Boolean deleteWithValidByIds(Collection<Long> ids, Boolean isValid) {
        if (isValid) {
            // 可在此扩展删除前业务校验
        }
        return stockBalanceMapper.deleteByIds(ids) > 0;
    }

}
