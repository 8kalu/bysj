package org.dromara.erp.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import lombok.RequiredArgsConstructor;
import org.dromara.common.core.domain.PageResult;
import org.dromara.common.core.exception.ServiceException;
import org.dromara.common.core.utils.StringUtils;
import org.dromara.common.mybatis.annotation.DataColumn;
import org.dromara.common.mybatis.annotation.DataPermission;
import org.dromara.common.mybatis.core.page.PageQuery;
import org.dromara.common.satoken.utils.LoginHelper;
import org.dromara.erp.domain.InvTransfer;
import org.dromara.erp.domain.InvTransferItem;
import org.dromara.erp.domain.MdItem;
import org.dromara.erp.domain.MdWarehouse;
import org.dromara.erp.domain.bo.TransferItemBo;
import org.dromara.erp.domain.bo.TransferSaveBo;
import org.dromara.erp.domain.enums.StockBizType;
import org.dromara.erp.domain.vo.export.TransferLineExportVo;
import org.dromara.erp.mapper.InvTransferItemMapper;
import org.dromara.erp.mapper.InvTransferMapper;
import org.dromara.erp.mapper.MdItemMapper;
import org.dromara.erp.mapper.MdWarehouseMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 库存调拨服务（M2-05）。
 *
 * <p>核心不变式：<b>一进一出必须在同一个事务里，且只走
 * {@code InvStockService.change()} 这个唯一库存入口</b>。
 * 这样行锁、流水、{@code after >= lockedQty} 校验全部复用既有逻辑，
 * 不会出现「只减不增」或「余额与流水对不上」。</p>
 *
 * <p>顺序固定：过账先源仓出、后目标仓入；红冲先源仓回补、后目标仓冲回。</p>
 *
 * @author erp
 */
@Service
@RequiredArgsConstructor
public class InvTransferService {

    private static final String DRAFT = "0";
    private static final String POSTED = "1";
    private static final String REVERSED = "2";

    private final InvTransferMapper transferMapper;
    private final InvTransferItemMapper transferItemMapper;
    private final MdWarehouseMapper warehouseMapper;
    private final MdItemMapper mdItemMapper;
    private final InvStockService invStockService;
    private final ErpNoGenerator noGenerator;

    /**
     * 新建调拨单（草稿），不动库存、不预占。
     * 同一物料的多行合并，避免过账时对同一库存行重复加锁。
     */
    @Transactional(rollbackFor = Exception.class)
    public Long create(TransferSaveBo bo) {
        checkWarehouses(bo.getFromWarehouseId(), bo.getToWarehouseId());
        if (bo.getItems() == null || bo.getItems().isEmpty()) {
            throw new ServiceException("调拨明细不能为空");
        }

        Map<Long, BigDecimal> merged = new LinkedHashMap<>();
        for (TransferItemBo it : bo.getItems()) {
            if (it == null || it.getItemId() == null) {
                throw new ServiceException("物料不能为空");
            }
            if (it.getQty() == null || it.getQty().signum() <= 0) {
                throw new ServiceException("调拨数量必须大于 0");
            }
            MdItem item = mdItemMapper.selectById(it.getItemId());
            if (item == null) {
                throw new ServiceException("物料不存在：" + it.getItemId());
            }
            merged.merge(it.getItemId(), it.getQty(), BigDecimal::add);
        }

        InvTransfer transfer = new InvTransfer();
        transfer.setTransferNo(noGenerator.transferNo());
        transfer.setFromWarehouseId(bo.getFromWarehouseId());
        transfer.setToWarehouseId(bo.getToWarehouseId());
        transfer.setTransferDate(bo.getTransferDate());
        transfer.setStatus(DRAFT);
        transfer.setOperatorId(LoginHelper.getUserId());
        transfer.setRemark(bo.getRemark());
        transferMapper.insert(transfer);

        for (Map.Entry<Long, BigDecimal> entry : merged.entrySet()) {
            InvTransferItem line = new InvTransferItem();
            line.setTransferId(transfer.getId());
            line.setItemId(entry.getKey());
            line.setQty(entry.getValue());
            transferItemMapper.insert(line);
        }
        return transfer.getId();
    }

    /**
     * 过账：源仓 -qty（TRANSFER_OUT）→ 目标仓 +qty（TRANSFER_IN），单事务。
     * 源仓可用量不足时 change() 抛异常，整个事务回滚，两仓与流水零变化。
     */
    @Transactional(rollbackFor = Exception.class)
    public void post(Long transferId) {
        // 先锁单据行：两个并发过账请求必须串行，第二个读到 status='1' 后被拒绝，
        // 否则会各自读到「草稿」并双扣库存（实测并发用例会暴露）。
        InvTransfer transfer = transferMapper.selectByIdForUpdate(transferId);
        if (transfer == null) {
            throw new ServiceException("调拨单不存在");
        }
        if (POSTED.equals(transfer.getStatus())) {
            throw new ServiceException("该调拨单已过账，不能重复过账");
        }
        if (REVERSED.equals(transfer.getStatus())) {
            throw new ServiceException("该调拨单已红冲，不能过账");
        }
        List<InvTransferItem> items = transferItemMapper.selectByTransferId(transferId);
        if (items.isEmpty()) {
            throw new ServiceException("调拨单没有明细，不能过账");
        }

        Long operatorId = LoginHelper.getUserId();
        for (InvTransferItem line : items) {
            BigDecimal qty = nz(line.getQty());
            if (qty.signum() <= 0) {
                throw new ServiceException("调拨数量必须大于 0");
            }
            invStockService.change(line.getItemId(), transfer.getFromWarehouseId(), null,
                StockBizType.TRANSFER_OUT, transfer.getTransferNo(), qty.negate(), operatorId);
            invStockService.change(line.getItemId(), transfer.getToWarehouseId(), null,
                StockBizType.TRANSFER_IN, transfer.getTransferNo(), qty, operatorId);
        }

        transfer.setStatus(POSTED);
        transfer.setPostTime(new Date());
        transferMapper.updateById(transfer);
    }

    /**
     * 红冲：源仓 +qty、目标仓 -qty，两笔流水统一记 TRANSFER_REVERSE。
     * 目标仓的货若已被卖掉，change() 会抛「库存不足」，事务整体回滚。
     */
    @Transactional(rollbackFor = Exception.class)
    public void reverse(Long transferId, String reason, String reverseType) {
        // 与 post() 共用同一把单据行锁，避免「过账中同时红冲」这类竞态
        InvTransfer transfer = transferMapper.selectByIdForUpdate(transferId);
        if (transfer == null) {
            throw new ServiceException("调拨单不存在或无权操作");
        }
        if (!POSTED.equals(transfer.getStatus())) {
            if (REVERSED.equals(transfer.getStatus())) {
                throw new ServiceException("该调拨单已红冲，不能重复红冲");
            }
            throw new ServiceException("只有已过账的调拨单才能红冲");
        }
        if (reason == null || reason.trim().isEmpty()) {
            throw new ServiceException("请填写红冲原因");
        }
        if (!"MISTAKE".equals(reverseType) && !"RETURN".equals(reverseType)) {
            throw new ServiceException("请选择红冲类型：MISTAKE 纠正错误 / RETURN 退回");
        }

        Long operatorId = LoginHelper.getUserId();
        List<InvTransferItem> items = transferItemMapper.selectByTransferId(transferId);
        for (InvTransferItem line : items) {
            BigDecimal qty = nz(line.getQty());
            if (qty.signum() <= 0) {
                continue;
            }
            invStockService.change(line.getItemId(), transfer.getFromWarehouseId(), null,
                StockBizType.TRANSFER_REVERSE, transfer.getTransferNo(), qty, operatorId);
            invStockService.change(line.getItemId(), transfer.getToWarehouseId(), null,
                StockBizType.TRANSFER_REVERSE, transfer.getTransferNo(), qty.negate(), operatorId);
        }

        transfer.setStatus(REVERSED);
        transfer.setReverseTime(new Date());
        transfer.setReverseBy(operatorId);
        transfer.setReverseReason(reason.trim());
        transfer.setReverseType(reverseType);
        transferMapper.updateById(transfer);
    }

    /** 分页查询（按创建部门 / 创建人做行级过滤，与入库单一致） */
    @DataPermission({
        @DataColumn(key = "deptName", value = "create_dept"),
        @DataColumn(key = "userName", value = "create_by")
    })
    public PageResult<InvTransfer> queryPage(String transferNo, Long fromWarehouseId,
                                             Long toWarehouseId, String status, PageQuery pageQuery) {
        LambdaQueryWrapper<InvTransfer> lqw = Wrappers.lambdaQuery();
        lqw.like(StringUtils.isNotBlank(transferNo), InvTransfer::getTransferNo, transferNo);
        lqw.eq(fromWarehouseId != null, InvTransfer::getFromWarehouseId, fromWarehouseId);
        lqw.eq(toWarehouseId != null, InvTransfer::getToWarehouseId, toWarehouseId);
        lqw.eq(StringUtils.isNotBlank(status), InvTransfer::getStatus, status);
        lqw.orderByDesc(InvTransfer::getCreateTime);
        Page<InvTransfer> page = transferMapper.selectPage(pageQuery.build(), lqw);
        return PageResult.build(page.getRecords(), page.getTotal());
    }

    /** 明细（先校验主单可见性，与入库单一致） */
    public List<InvTransferItem> queryItems(Long transferId) {
        if (transferMapper.selectById(transferId) == null) {
            throw new ServiceException("无权查看该调拨单");
        }
        return transferItemMapper.selectByTransferId(transferId);
    }

    /** 导出明细（与列表同源口径，名称在 SQL 里 join 好） */
    public List<TransferLineExportVo> exportLines(String transferNo, Long fromWarehouseId,
                                                  Long toWarehouseId, String status) {
        return transferMapper.exportLines(transferNo, fromWarehouseId, toWarehouseId, status);
    }

    private void checkWarehouses(Long fromId, Long toId) {
        if (fromId == null || toId == null) {
            throw new ServiceException("源仓库和目标仓库不能为空");
        }
        if (fromId.equals(toId)) {
            throw new ServiceException("源仓库和目标仓库不能相同");
        }
        MdWarehouse from = warehouseMapper.selectById(fromId);
        MdWarehouse to = warehouseMapper.selectById(toId);
        if (from == null || to == null) {
            throw new ServiceException("仓库不存在：" + (from == null ? fromId : toId));
        }
    }

    private static BigDecimal nz(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }
}
