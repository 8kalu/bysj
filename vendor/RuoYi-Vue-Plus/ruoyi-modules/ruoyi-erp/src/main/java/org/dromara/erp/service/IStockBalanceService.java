package org.dromara.erp.service;

import org.dromara.erp.domain.vo.StockBalanceVo;
import org.dromara.erp.domain.bo.StockBalanceBo;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.mybatis.core.page.PageQuery;

import java.util.List;

/**
 * 库存余额Service接口
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
public interface IStockBalanceService {

    /**
     * 查询库存余额
     *
     * @param id 主键
     * @return 库存余额
     */
    StockBalanceVo queryById(Long id);

    /**
     * 分页查询库存余额列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 库存余额分页列表
     */
    PageResult<StockBalanceVo> queryPageList(StockBalanceBo bo, PageQuery pageQuery);

    /**
     * 查询符合条件的库存余额列表
     *
     * @param bo 查询条件
     * @return 库存余额列表
     */
    List<StockBalanceVo> queryList(StockBalanceBo bo);
}
