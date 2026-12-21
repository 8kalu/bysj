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
import org.dromara.erp.domain.bo.MdCustomerBo;
import org.dromara.erp.domain.vo.MdCustomerVo;
import org.dromara.erp.domain.MdCustomer;
import org.dromara.erp.mapper.MdCustomerMapper;
import org.dromara.erp.service.IMdCustomerService;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Collection;

/**
 * 客户主数据Service业务层处理
 *
 * @author zhanghan
 * @date 2026-10-18 16:53:49
 */
@Slf4j
@RequiredArgsConstructor
@Service
public class MdCustomerServiceImpl implements IMdCustomerService {

    private final MdCustomerMapper mdCustomerMapper;

    /**
     * 查询客户主数据
     *
     * @param id 主键
     * @return 客户主数据
     */
    @Override
    public MdCustomerVo queryById(Long id) {
        return mdCustomerMapper.selectVoById(id);
    }

    /**
     * 分页查询客户主数据列表
     *
     * @param bo        查询条件
     * @param pageQuery 分页参数
     * @return 客户主数据分页列表
     */
    @Override
    public PageResult<MdCustomerVo> queryPageList(MdCustomerBo bo, PageQuery pageQuery) {
        LambdaQueryWrapper<MdCustomer> lqw = buildQueryWrapper(bo);
        Page<MdCustomerVo> result = mdCustomerMapper.selectVoPage(pageQuery.build(), lqw);
        return PageResult.build(result.getRecords(), result.getTotal());
    }

    /**
     * 查询符合条件的客户主数据列表
     *
     * @param bo 查询条件
     * @return 客户主数据列表
     */
    @Override
    public List<MdCustomerVo> queryList(MdCustomerBo bo) {
        LambdaQueryWrapper<MdCustomer> lqw = buildQueryWrapper(bo);
        return mdCustomerMapper.selectVoList(lqw);
    }


    private LambdaQueryWrapper<MdCustomer> buildQueryWrapper(MdCustomerBo bo) {
        return QueryBuilder.lambda(MdCustomer.class)
            .eqIfText(MdCustomer::getCustomerCode, bo.getCustomerCode())
            .likeIfText(MdCustomer::getCustomerName, bo.getCustomerName())
            .eqIfText(MdCustomer::getContact, bo.getContact())
            .eqIfText(MdCustomer::getPhone, bo.getPhone())
            .eqIfText(MdCustomer::getEmail, bo.getEmail())
            .eqIfText(MdCustomer::getCountry, bo.getCountry())
            .eqIfText(MdCustomer::getCurrency, bo.getCurrency())
            .eqIfText(MdCustomer::getPlatform, bo.getPlatform())
            .eqIfText(MdCustomer::getPlatformAccount, bo.getPlatformAccount())
            .eqIfPresent(MdCustomer::getCreditDays, bo.getCreditDays())
            .eqIfText(MdCustomer::getLevel, bo.getLevel())
            .eqIfText(MdCustomer::getStatus, bo.getStatus())
            .orderByAsc(MdCustomer::getId)
            .build();
    }

    /**
     * 新增客户主数据
     *
     * @param bo 客户主数据
     * @return 是否新增成功
     */
    @Override
    public Boolean insertByBo(MdCustomerBo bo) {
        MdCustomer add = MapstructUtils.convert(bo, MdCustomer.class);
        validEntityBeforeSave(add);
        boolean flag = mdCustomerMapper.insert(add) > 0;
        if (flag) {
            bo.setId(add.getId());
        }
        return flag;
    }

    /**
     * 修改客户主数据
     *
     * @param bo 客户主数据
     * @return 是否修改成功
     */
    @Override
    public Boolean updateByBo(MdCustomerBo bo) {
        MdCustomer update = MapstructUtils.convert(bo, MdCustomer.class);
        validEntityBeforeSave(update);
        return mdCustomerMapper.updateById(update) > 0;
    }



    /**
     * 保存前的数据校验
     */
    private void validEntityBeforeSave(MdCustomer entity) {
        // 可在此扩展通用业务校验
    }


    /**
     * 校验并批量删除客户主数据信息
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
        return mdCustomerMapper.deleteByIds(ids) > 0;
    }

}
