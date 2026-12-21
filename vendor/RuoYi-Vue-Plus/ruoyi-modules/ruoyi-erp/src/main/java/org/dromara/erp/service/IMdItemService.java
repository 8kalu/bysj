package org.dromara.erp.service;

import org.dromara.erp.domain.vo.MdItemVo;
import org.dromara.erp.domain.bo.MdItemBo;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.mybatis.core.page.PageQuery;

import java.util.Collection;
import java.util.List;

/**
 * 物料主数据Service接口
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
public interface IMdItemService {

    /**
     * 查询物料主数据
     *
     * @param id 主键
     * @return 物料主数据
     */
    MdItemVo queryById(Long id);

    /**
     * 分页查询物料主数据列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 物料主数据分页列表
     */
    PageResult<MdItemVo> queryPageList(MdItemBo bo, PageQuery pageQuery);

    /**
     * 查询符合条件的物料主数据列表
     *
     * @param bo 查询条件
     * @return 物料主数据列表
     */
    List<MdItemVo> queryList(MdItemBo bo);


    /**
     * 新增物料主数据
     *
     * @param bo 物料主数据
     * @return 是否新增成功
     */
    Boolean insertByBo(MdItemBo bo);

    /**
     * 修改物料主数据
     *
     * @param bo 物料主数据
     * @return 是否修改成功
     */
    Boolean updateByBo(MdItemBo bo);



    /**
     * 校验并批量删除物料主数据信息
     *
     * @param ids     待删除的主键集合
     * @param isValid 是否进行有效性校验
     * @return 是否删除成功
     */
    Boolean deleteWithValidByIds(Collection<Long> ids, Boolean isValid);

}
