<template>
  <div class="erp-page app-container statement-page">
    <ErpPageHeader title="供应商对账单" description="按供应商与月份核对已过账入库金额" />
    <div class="title-bar">
      <span class="tip">按自然月统计已过账 / 已红冲入库单；红冲按净额冲减；金额按本位币汇总</span>
    </div>

    <el-form :inline="true" class="filter-bar" @submit.prevent>
      <el-form-item label="对账月份">
        <el-date-picker v-model="query.month" type="month" value-format="YYYY-MM" placeholder="选择月份" style="width: 160px" />
      </el-form-item>
      <el-form-item label="供应商">
        <el-select v-model="query.supplierId" clearable filterable placeholder="全部供应商" style="width: 220px">
          <el-option v-for="s in suppliers" :key="s.id" :label="s.supplierName" :value="s.id" />
        </el-select>
      </el-form-item>
      <el-form-item class="action-bar">
        <el-button type="primary" icon="Search" :loading="loading" @click="loadData">查询</el-button>
        <el-button icon="Download" :disabled="result.lines.length === 0" @click="handleExport">导出 Excel</el-button>
        <el-button icon="Printer" @click="handlePrint">打印</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="16" class="summary">
      <el-col :span="8">
        <el-card shadow="never">
          <div class="label">本期应付（本位币 ¥）</div>
          <div class="num">¥ {{ money(result.totalBase) }}</div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <div class="label">单据数 / 明细行数</div>
          <div class="num">{{ result.totalDocs }} / {{ result.totalLines }}</div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <div class="label">涉及供应商 / 币种</div>
          <div class="num">{{ result.bySupplier.length }} / {{ result.byCurrency.length }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :span="12">
        <h4>按供应商小计</h4>
        <el-table :data="result.bySupplier" border size="small" empty-text="本期无数据">
          <el-table-column prop="supplierName" label="供应商" min-width="140" />
          <el-table-column prop="docs" label="单据数" width="90" align="center" />
          <el-table-column label="应付（本位币）" min-width="140" align="right">
            <template #default="{ row }">¥ {{ money(row.totalBase) }}</template>
          </el-table-column>
        </el-table>
      </el-col>
      <el-col :span="12">
        <h4>按币种小计</h4>
        <el-table :data="result.byCurrency" border size="small" empty-text="本期无数据">
          <el-table-column prop="currency" label="币种" width="90" align="center" />
          <el-table-column prop="docs" label="单据数" width="90" align="center" />
          <el-table-column label="原币净额" min-width="130" align="right">
            <template #default="{ row }">{{ money(row.totalAmount) }}</template>
          </el-table-column>
          <el-table-column label="折本位币" min-width="130" align="right">
            <template #default="{ row }">¥ {{ money(row.totalBase) }}</template>
          </el-table-column>
        </el-table>
      </el-col>
    </el-row>

    <h4 class="mt16">单据明细（{{ query.month }}）</h4>
    <el-table :data="result.lines" border size="small" v-loading="loading" empty-text="本期无对账数据，可切换月份">
      <el-table-column prop="receiptNo" label="入库单号" min-width="160" />
      <el-table-column prop="receiptDate" label="入库日期" width="110" align="center" />
      <el-table-column prop="supplierName" label="供应商" min-width="130" />
      <el-table-column prop="orderNo" label="采购订单" min-width="150" />
      <el-table-column prop="currency" label="币种" width="80" align="center" />
      <el-table-column prop="exchangeRate" label="汇率" width="90" align="right" />
      <el-table-column label="原币金额" min-width="120" align="right">
        <template #default="{ row }">
          <span :class="{ muted: row.status === '2' }">{{ money(row.amount) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="本位币金额" min-width="130" align="right">
        <template #default="{ row }">
          <span :class="{ muted: row.status === '2' }">¥ {{ money(row.amountBase) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="row.status === '2' ? 'danger' : 'success'" size="small">{{ row.statusText }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="reverseType" label="红冲类型" width="100" align="center" />
      <el-table-column prop="lineCount" label="明细行数" width="90" align="center" />
    </el-table>
    <div class="foot-note">
      金额 = Σ 实收数量 × 订单行单价（原币），本位币 = 原币 × 订单汇率；红冲单明细保留可追溯但金额置 0、不计入合计
      （红冲是状态改写而非新增负单，取负会双扣），跨月红冲扣减原单据所属月。草稿单与无单入库不参与对账。
    </div>
  </div>
</template>

<script setup name="SupplierStatement" lang="ts">
import { ElMessage } from 'element-plus';
import { exportSupplierStatement, getSupplierStatement } from '@/api/erp/statement';
import type { SupplierStatementVo } from '@/api/erp/statement/types';
import { listSupplier } from '@/api/erp/supplier';

const now = new Date();
const currentMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;

const loading = ref(false);
const suppliers = ref<any[]>([]);
const query = reactive<{ month: string; supplierId?: number | string }>({
  month: currentMonth,
  supplierId: undefined
});
const result = reactive<SupplierStatementVo>({
  month: query.month,
  lines: [],
  bySupplier: [],
  byCurrency: [],
  totalBase: 0,
  totalDocs: 0,
  totalLines: 0
});

const money = (v: any) =>
  Number(v ?? 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function assign(data: SupplierStatementVo) {
  Object.assign(result, {
    month: data.month,
    lines: data.lines || [],
    bySupplier: data.bySupplier || [],
    byCurrency: data.byCurrency || [],
    totalBase: data.totalBase ?? 0,
    totalDocs: data.totalDocs ?? 0,
    totalLines: data.totalLines ?? 0
  });
}

async function loadOptions() {
  const res: any = await listSupplier({ pageNum: 1, pageSize: 200 });
  suppliers.value = res.data?.rows || [];
}

async function loadData() {
  if (!query.month) {
    ElMessage.warning('请选择对账月份');
    return;
  }
  loading.value = true;
  try {
    const res: any = await getSupplierStatement({ month: query.month, supplierId: query.supplierId || undefined });
    if (res.code !== undefined && res.code !== 200) {
      ElMessage.error(res.msg || '查询失败');
      return;
    }
    assign(res.data as SupplierStatementVo);
  } finally {
    loading.value = false;
  }
}

function handleExport() {
  exportSupplierStatement(
    { month: query.month, supplierId: query.supplierId || undefined },
    `供应商对账单_${query.month}.xlsx`
  );
}

function handlePrint() {
  window.print();
}

onMounted(async () => {
  await loadOptions();
  await loadData();
});
</script>

<style scoped>
.title-bar {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 12px;
}
.title-bar h3 {
  margin: 0;
}
.tip {
  color: #909399;
  font-size: 12px;
}
.summary {
  margin-bottom: 16px;
}
.summary .label {
  color: #909399;
  font-size: 12px;
}
.summary .num {
  font-size: 22px;
  font-weight: 600;
  margin-top: 6px;
}
h4 {
  margin: 8px 0;
}
.mt16 {
  margin-top: 16px;
}
.muted {
  color: #c0c4cc;
}
.foot-note {
  margin-top: 10px;
  color: #909399;
  font-size: 12px;
  line-height: 1.7;
}
@media print {
  .filter-bar,
  .action-bar {
    display: none !important;
  }
  .tip {
    display: none;
  }
}
</style>
