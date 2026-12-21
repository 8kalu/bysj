package org.dromara.erp.service;

import org.dromara.erp.domain.vo.MdSupplierVo;
import org.dromara.erp.domain.bo.MdSupplierBo;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.mybatis.core.page.PageQuery;

import java.util.Collection;
import java.util.List;

/**
 * 供应商主数据Service接口
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
public interface IMdSupplierService {

    /**
     * 查询供应商主数据
     *
     * @param id 主键
     * @return 供应商主数据
     */
    MdSupplierVo queryById(Long id);

    /**
     * 分页查询供应商主数据列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 供应商主数据分页列表
     */
    PageResult<MdSupplierVo> queryPageList(MdSupplierBo bo, PageQuery pageQuery);

    /**
     * 查询符合条件的供应商主数据列表
     *
     * @param bo 查询条件
     * @return 供应商主数据列表
     */
    List<MdSupplierVo> queryList(MdSupplierBo bo);


    /**
     * 新增供应商主数据
     *
     * @param bo 供应商主数据
     * @return 是否新增成功
     */
    Boolean insertByBo(MdSupplierBo bo);

    /**
     * 修改供应商主数据
     *
     * @param bo 供应商主数据
     * @return 是否修改成功
     */
    Boolean updateByBo(MdSupplierBo bo);



    /**
     * 校验并批量删除供应商主数据信息
     *
     * @param ids     待删除的主键集合
     * @param isValid 是否进行有效性校验
     * @return 是否删除成功
     */
    Boolean deleteWithValidByIds(Collection<Long> ids, Boolean isValid);

}
