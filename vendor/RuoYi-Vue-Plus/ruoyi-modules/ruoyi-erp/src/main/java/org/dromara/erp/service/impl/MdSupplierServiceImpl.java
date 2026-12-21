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
import org.dromara.erp.domain.bo.MdSupplierBo;
import org.dromara.erp.domain.vo.MdSupplierVo;
import org.dromara.erp.domain.MdSupplier;
import org.dromara.erp.mapper.MdSupplierMapper;
import org.dromara.erp.service.IMdSupplierService;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Collection;

/**
 * 供应商主数据Service业务层处理
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Slf4j
@RequiredArgsConstructor
@Service
public class MdSupplierServiceImpl implements IMdSupplierService {

    private final MdSupplierMapper mdSupplierMapper;

    /**
     * 查询供应商主数据
     *
     * @param id 主键
     * @return 供应商主数据
     */
    @Override
    public MdSupplierVo queryById(Long id) {
        return mdSupplierMapper.selectVoById(id);
    }

    /**
     * 分页查询供应商主数据列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 供应商主数据分页列表
     */
    @Override
    public PageResult<MdSupplierVo> queryPageList(MdSupplierBo bo, PageQuery pageQuery) {
        LambdaQueryWrapper<MdSupplier> lqw = buildQueryWrapper(bo);
        Page<MdSupplierVo> result = mdSupplierMapper.selectVoPage(pageQuery.build(), lqw);
        return PageResult.build(result.getRecords(), result.getTotal());
    }

    /**
     * 查询符合条件的供应商主数据列表
     *
     * @param bo 查询条件
     * @return 供应商主数据列表
     */
    @Override
    public List<MdSupplierVo> queryList(MdSupplierBo bo) {
        LambdaQueryWrapper<MdSupplier> lqw = buildQueryWrapper(bo);
        return mdSupplierMapper.selectVoList(lqw);
    }


    private LambdaQueryWrapper<MdSupplier> buildQueryWrapper(MdSupplierBo bo) {
        return QueryBuilder.lambda(MdSupplier.class)
            .eqIfText(MdSupplier::getSupplierCode, bo.getSupplierCode())
            .likeIfText(MdSupplier::getSupplierName, bo.getSupplierName())
            .eqIfText(MdSupplier::getContact, bo.getContact())
            .eqIfText(MdSupplier::getPhone, bo.getPhone())
            .eqIfText(MdSupplier::getEmail, bo.getEmail())
            .eqIfText(MdSupplier::getLevel, bo.getLevel())
            .eqIfPresent(MdSupplier::getPaymentDays, bo.getPaymentDays())
            .eqIfText(MdSupplier::getCountry, bo.getCountry())
            .eqIfText(MdSupplier::getCurrency, bo.getCurrency())
            .eqIfText(MdSupplier::getStatus, bo.getStatus())
            .orderByAsc(MdSupplier::getId)
            .build();
    }

    /**
     * 新增供应商主数据
     *
     * @param bo 供应商主数据
     * @return 是否新增成功
     */
    @Override
    public Boolean insertByBo(MdSupplierBo bo) {
        MdSupplier add = MapstructUtils.convert(bo, MdSupplier.class);
        validEntityBeforeSave(add);
        boolean flag = mdSupplierMapper.insert(add) > 0;
        if (flag) {
            bo.setId(add.getId());
        }
        return flag;
    }

    /**
     * 修改供应商主数据
     *
     * @param bo 供应商主数据
     * @return 是否修改成功
     */
    @Override
    public Boolean updateByBo(MdSupplierBo bo) {
        MdSupplier update = MapstructUtils.convert(bo, MdSupplier.class);
        validEntityBeforeSave(update);
        return mdSupplierMapper.updateById(update) > 0;
    }



    /**
     * 保存前的数据校验
     */
    private void validEntityBeforeSave(MdSupplier entity) {
        // 可在此扩展通用业务校验
    }


    /**
     * 校验并批量删除供应商主数据信息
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
        return mdSupplierMapper.deleteByIds(ids) > 0;
    }

}
