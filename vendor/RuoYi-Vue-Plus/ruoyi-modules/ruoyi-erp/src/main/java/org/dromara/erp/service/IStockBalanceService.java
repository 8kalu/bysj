package org.dromara.erp.service;

import org.dromara.erp.domain.vo.StockBalanceVo;
import org.dromara.erp.domain.bo.StockBalanceBo;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.mybatis.core.page.PageQuery;

import java.util.Collection;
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


    /**
     * 新增库存余额
     *
     * @param bo 库存余额
     * @return 是否新增成功
     */
    Boolean insertByBo(StockBalanceBo bo);

    /**
     * 修改库存余额
     *
     * @param bo 库存余额
     * @return 是否修改成功
     */
    Boolean updateByBo(StockBalanceBo bo);



    /**
     * 校验并批量删除库存余额信息
     *
     * @param ids     待删除的主键集合
     * @param isValid 是否进行有效性校验
     * @return 是否删除成功
     */
    Boolean deleteWithValidByIds(Collection<Long> ids, Boolean isValid);

}
