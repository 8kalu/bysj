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
import org.dromara.erp.domain.bo.MdItemBo;
import org.dromara.erp.domain.vo.MdItemVo;
import org.dromara.erp.domain.MdItem;
import org.dromara.erp.mapper.MdItemMapper;
import org.dromara.erp.service.IMdItemService;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Collection;

/**
 * 物料主数据Service业务层处理
 *
 * @author zhanghan
 * @date 2026-10-18 15:37:46
 */
@Slf4j
@RequiredArgsConstructor
@Service
public class MdItemServiceImpl implements IMdItemService {

    private final MdItemMapper mdItemMapper;

    /**
     * 查询物料主数据
     *
     * @param id 主键
     * @return 物料主数据
     */
    @Override
    public MdItemVo queryById(Long id) {
        return mdItemMapper.selectVoById(id);
    }

    /**
     * 分页查询物料主数据列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 物料主数据分页列表
     */
    @Override
    public PageResult<MdItemVo> queryPageList(MdItemBo bo, PageQuery pageQuery) {
        LambdaQueryWrapper<MdItem> lqw = buildQueryWrapper(bo);
        Page<MdItemVo> result = mdItemMapper.selectVoPage(pageQuery.build(), lqw);
        return PageResult.build(result.getRecords(), result.getTotal());
    }

    /**
     * 查询符合条件的物料主数据列表
     *
     * @param bo 查询条件
     * @return 物料主数据列表
     */
    @Override
    public List<MdItemVo> queryList(MdItemBo bo) {
        LambdaQueryWrapper<MdItem> lqw = buildQueryWrapper(bo);
        return mdItemMapper.selectVoList(lqw);
    }


    private LambdaQueryWrapper<MdItem> buildQueryWrapper(MdItemBo bo) {
        return QueryBuilder.lambda(MdItem.class)
            .eqIfText(MdItem::getItemCode, bo.getItemCode())
            .likeIfText(MdItem::getItemName, bo.getItemName())
            .eqIfText(MdItem::getSpec, bo.getSpec())
            .eqIfText(MdItem::getUnit, bo.getUnit())
            .eqIfText(MdItem::getCategory, bo.getCategory())
            .eqIfPresent(MdItem::getSafetyStock, bo.getSafetyStock())
            .eqIfPresent(MdItem::getStandardPrice, bo.getStandardPrice())
            .eqIfText(MdItem::getHsCode, bo.getHsCode())
            .eqIfText(MdItem::getOriginCountry, bo.getOriginCountry())
            .eqIfPresent(MdItem::getWeight, bo.getWeight())
            .eqIfPresent(MdItem::getVolume, bo.getVolume())
            .eqIfText(MdItem::getStatus, bo.getStatus())
            .orderByAsc(MdItem::getId)
            .build();
    }

    /**
     * 新增物料主数据
     *
     * @param bo 物料主数据
     * @return 是否新增成功
     */
    @Override
    public Boolean insertByBo(MdItemBo bo) {
        MdItem add = MapstructUtils.convert(bo, MdItem.class);
        validEntityBeforeSave(add);
        boolean flag = mdItemMapper.insert(add) > 0;
        if (flag) {
            bo.setId(add.getId());
        }
        return flag;
    }

    /**
     * 修改物料主数据
     *
     * @param bo 物料主数据
     * @return 是否修改成功
     */
    @Override
    public Boolean updateByBo(MdItemBo bo) {
        MdItem update = MapstructUtils.convert(bo, MdItem.class);
        validEntityBeforeSave(update);
        return mdItemMapper.updateById(update) > 0;
    }



    /**
     * 保存前的数据校验
     */
    private void validEntityBeforeSave(MdItem entity) {
        // 可在此扩展通用业务校验
    }


    /**
     * 校验并批量删除物料主数据信息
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
        return mdItemMapper.deleteByIds(ids) > 0;
    }

}
