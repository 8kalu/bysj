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
import org.dromara.erp.domain.bo.MdWarehouseBo;
import org.dromara.erp.domain.vo.MdWarehouseVo;
import org.dromara.erp.domain.MdWarehouse;
import org.dromara.erp.mapper.MdWarehouseMapper;
import org.dromara.erp.service.IMdWarehouseService;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Collection;

/**
 * 仓库主数据Service业务层处理
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Slf4j
@RequiredArgsConstructor
@Service
public class MdWarehouseServiceImpl implements IMdWarehouseService {

    private final MdWarehouseMapper mdWarehouseMapper;

    /**
     * 查询仓库主数据
     *
     * @param id 主键
     * @return 仓库主数据
     */
    @Override
    public MdWarehouseVo queryById(Long id) {
        return mdWarehouseMapper.selectVoById(id);
    }

    /**
     * 分页查询仓库主数据列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 仓库主数据分页列表
     */
    @Override
    public PageResult<MdWarehouseVo> queryPageList(MdWarehouseBo bo, PageQuery pageQuery) {
        LambdaQueryWrapper<MdWarehouse> lqw = buildQueryWrapper(bo);
        Page<MdWarehouseVo> result = mdWarehouseMapper.selectVoPage(pageQuery.build(), lqw);
        return PageResult.build(result.getRecords(), result.getTotal());
    }

    /**
     * 查询符合条件的仓库主数据列表
     *
     * @param bo 查询条件
     * @return 仓库主数据列表
     */
    @Override
    public List<MdWarehouseVo> queryList(MdWarehouseBo bo) {
        LambdaQueryWrapper<MdWarehouse> lqw = buildQueryWrapper(bo);
        return mdWarehouseMapper.selectVoList(lqw);
    }


    private LambdaQueryWrapper<MdWarehouse> buildQueryWrapper(MdWarehouseBo bo) {
        return QueryBuilder.lambda(MdWarehouse.class)
            .eqIfText(MdWarehouse::getWarehouseCode, bo.getWarehouseCode())
            .likeIfText(MdWarehouse::getWarehouseName, bo.getWarehouseName())
            .eqIfText(MdWarehouse::getWarehouseType, bo.getWarehouseType())
            .eqIfText(MdWarehouse::getCountry, bo.getCountry())
            .eqIfText(MdWarehouse::getAddress, bo.getAddress())
            .eqIfText(MdWarehouse::getStatus, bo.getStatus())
            .orderByAsc(MdWarehouse::getId)
            .build();
    }

    /**
     * 新增仓库主数据
     *
     * @param bo 仓库主数据
     * @return 是否新增成功
     */
    @Override
    public Boolean insertByBo(MdWarehouseBo bo) {
        MdWarehouse add = MapstructUtils.convert(bo, MdWarehouse.class);
        validEntityBeforeSave(add);
        boolean flag = mdWarehouseMapper.insert(add) > 0;
        if (flag) {
            bo.setId(add.getId());
        }
        return flag;
    }

    /**
     * 修改仓库主数据
     *
     * @param bo 仓库主数据
     * @return 是否修改成功
     */
    @Override
    public Boolean updateByBo(MdWarehouseBo bo) {
        MdWarehouse update = MapstructUtils.convert(bo, MdWarehouse.class);
        validEntityBeforeSave(update);
        return mdWarehouseMapper.updateById(update) > 0;
    }



    /**
     * 保存前的数据校验
     */
    private void validEntityBeforeSave(MdWarehouse entity) {
        // 可在此扩展通用业务校验
    }


    /**
     * 校验并批量删除仓库主数据信息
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
        return mdWarehouseMapper.deleteByIds(ids) > 0;
    }

}
