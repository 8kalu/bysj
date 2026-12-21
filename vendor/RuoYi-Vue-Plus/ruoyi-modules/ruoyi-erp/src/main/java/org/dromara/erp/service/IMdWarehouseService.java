package org.dromara.erp.service;

import org.dromara.erp.domain.vo.MdWarehouseVo;
import org.dromara.erp.domain.bo.MdWarehouseBo;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.mybatis.core.page.PageQuery;

import java.util.Collection;
import java.util.List;

/**
 * 仓库主数据Service接口
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
public interface IMdWarehouseService {

    /**
     * 查询仓库主数据
     *
     * @param id 主键
     * @return 仓库主数据
     */
    MdWarehouseVo queryById(Long id);

    /**
     * 分页查询仓库主数据列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 仓库主数据分页列表
     */
    PageResult<MdWarehouseVo> queryPageList(MdWarehouseBo bo, PageQuery pageQuery);

    /**
     * 查询符合条件的仓库主数据列表
     *
     * @param bo 查询条件
     * @return 仓库主数据列表
     */
    List<MdWarehouseVo> queryList(MdWarehouseBo bo);


    /**
     * 新增仓库主数据
     *
     * @param bo 仓库主数据
     * @return 是否新增成功
     */
    Boolean insertByBo(MdWarehouseBo bo);

    /**
     * 修改仓库主数据
     *
     * @param bo 仓库主数据
     * @return 是否修改成功
     */
    Boolean updateByBo(MdWarehouseBo bo);



    /**
     * 校验并批量删除仓库主数据信息
     *
     * @param ids     待删除的主键集合
     * @param isValid 是否进行有效性校验
     * @return 是否删除成功
     */
    Boolean deleteWithValidByIds(Collection<Long> ids, Boolean isValid);

}
