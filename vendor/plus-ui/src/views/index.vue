<template>
  <div class="app-container dashboard erp-page">
    <ErpPageHeader title="工作概览" :description="today">
      <template #actions>
        <el-button plain icon="Refresh" :loading="loading" @click="load">刷新</el-button>
        <el-button v-if="canOpen('/erp/workbench')" type="primary" @click="go('/erp/workbench')">智能工作台</el-button>
      </template>
    </ErpPageHeader>

    <el-row :gutter="14" class="kpi-row">
      <el-col v-for="k in kpis" :key="k.label" :xs="12" :sm="12" :md="6">
        <div class="kpi-card" :class="[k.tone, { clickable: k.path }]" @click="k.path && go(k.path)">
          <div class="kpi-label">{{ k.label }}</div>
          <div class="kpi-value">{{ k.value }}</div>
          <div class="kpi-hint">{{ k.hint }}</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="14">
      <el-col :xs="24" :md="8">
        <el-card shadow="never" class="panel">
          <template #header><span class="panel-title">待办</span></template>
          <div v-for="t in todos" :key="t.label" class="todo" :class="{ hot: t.count > 0 }" @click="go(t.path)">
            <span class="dot" :class="t.level"></span>
            <div class="todo-main">
              <div class="todo-label">{{ t.label }}</div>
              <div class="todo-hint">{{ t.hint }}</div>
            </div>
            <span class="todo-count">{{ t.count }}</span>
          </div>
        </el-card>
      </el-col>

      <el-col :xs="24" :md="8">
        <el-card shadow="never" class="panel">
          <template #header>
            <div class="panel-head">
              <span class="panel-title">最近采购单</span>
              <el-button link type="primary" size="small" v-if="canOpen('/erp/po')" @click="go('/erp/po')">全部</el-button>
            </div>
          </template>
          <el-table :data="data.recentPo || []" size="small" :show-header="false">
            <el-table-column min-width="150">
              <template #default="{ row }">
                <div class="cell-main">{{ row.orderNo }}</div>
                <div class="cell-sub">{{ row.supplierName || '-' }}</div>
              </template>
            </el-table-column>
            <el-table-column min-width="115" align="right">
              <template #default="{ row }">
                <div class="cell-main">{{ money(row.totalAmount, row.currency) }}</div>
                <div class="cell-sub">{{ poStatus(row.status) }}</div>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!data.recentPo || !data.recentPo.length" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>

      <el-col :xs="24" :md="8">
        <el-card shadow="never" class="panel">
          <template #header>
            <div class="panel-head">
              <span class="panel-title">最近销售单</span>
              <el-button link type="primary" size="small" v-if="canOpen('/erp/so')" @click="go('/erp/so')">全部</el-button>
            </div>
          </template>
          <el-table :data="data.recentSo || []" size="small" :show-header="false">
            <el-table-column min-width="150">
              <template #default="{ row }">
                <div class="cell-main">{{ row.orderNo }}</div>
                <div class="cell-sub">{{ row.customerName || '-' }}</div>
              </template>
            </el-table-column>
            <el-table-column min-width="115" align="right">
              <template #default="{ row }">
                <div class="cell-main">{{ money(row.totalAmount, row.currency) }}</div>
                <div class="cell-sub">{{ soStatus(row.status) }}</div>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!data.recentSo || !data.recentSo.length" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" class="panel quick">
      <template #header><span class="panel-title">快捷入口</span></template>
      <div class="quick-grid">
        <div v-for="q in QUICK.filter((entry) => canOpen(entry.path))" :key="q.path" class="quick-item" @click="go(q.path)">
          <span>{{ q.label }}</span>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup name="Index" lang="ts">
import { getDashboard } from '@/api/erp/dashboard';
const canOpen = (path: string) => router.getRoutes().some((route) => route.path === path);

const router = useRouter();
const loading = ref(false);
const data = ref<any>({ poStatus: {}, soStatus: {}, recentPo: [], recentSo: [] });

const QUICK = [
  { label: '采购订单', path: '/erp/po' },
  { label: '入库单', path: '/erp/receipt' },
  { label: '销售订单', path: '/erp/so' },
  { label: '出库单', path: '/erp/shipment' },
  { label: '物料主数据', path: '/erp/item' },
  { label: '库存余额', path: '/erp/stockBalance' },
  { label: '智能工作台', path: '/erp/workbench' }
];

const PO_STATUS: Record<string, string> = { '0': '草稿', '1': '已审核', '2': '部分入库', '3': '全部入库', '4': '已关闭' };
const SO_STATUS: Record<string, string> = { '0': '草稿', '1': '已审核', '2': '部分发货', '3': '全部发货', '4': '已关闭' };

const today = computed(() =>
  new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' })
);
const poStatus = (s: string) => PO_STATUS[s] || s;
const soStatus = (s: string) => SO_STATUS[s] || s;
const money = (value: number | string | undefined, currency = 'CNY') => {
  if (value == null) return '—';
  const amount = Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return currency === 'CNY' ? `¥${amount}` : `${currency} ${amount}`;
};

const kpis = computed(() => [
  { label: '本月采购额', value: money(data.value.poMonthAmount), hint: '已审核及入库订单合计', tone: 'blue' },
  { label: '本月销售额', value: money(data.value.soMonthAmount), hint: '已审核及发货订单合计', tone: 'green' },
  { label: '库存总金额', value: money(data.value.stockAmount), hint: '按物料标准成本估算', tone: 'purple' },
  { label: '库存预警', value: data.value.stockAlertCount ?? 0, hint: '点击查看预警物料', tone: 'amber', path: '/erp/stockAlert' }
]);

const todos = computed(() => [
  { label: '待审核采购单', hint: '草稿状态，审核后生效', count: data.value.poStatus?.['0'] ?? 0, level: 'blue', path: '/erp/po' },
  { label: '待过账入库单', hint: '已建单未入库，库存未增加', count: data.value.receiptDraft ?? 0, level: 'green', path: '/erp/receipt' },
  { label: '待审核销售单', hint: '草稿状态，审核后占用库存', count: data.value.soStatus?.['0'] ?? 0, level: 'blue', path: '/erp/so' },
  { label: '待过账出库单', hint: '已建单未出库，库存未扣减', count: data.value.shipmentDraft ?? 0, level: 'green', path: '/erp/shipment' },
  { label: '超期未收满', hint: '已过交期仍有未收明细', count: data.value.overdueReceiptLines ?? 0, level: 'red', path: '/erp/po' }
]);

async function load() {
  loading.value = true;
  try {
    const res: any = await getDashboard();
    data.value = res.data || {};
  } finally {
    loading.value = false;
  }
}

const go = (path: string) => {
  if (canOpen(path)) router.push(path);
};

onMounted(load);
</script>

<style scoped>
.dashboard {
  padding-top: 12px;
}
.dash-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.dash-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}
.dash-sub {
  margin: 4px 0 0;
  font-size: 12px;
  color: #909399;
}
.kpi-row {
  margin-bottom: 14px;
}
.kpi-card {
  border-radius: 8px;
  padding: 14px 16px;
  color: #fff;
  min-height: 96px;
  box-sizing: border-box;
}
.kpi-card.blue {
  background: linear-gradient(135deg, #4b8bf5, #2f6fe0);
}
.kpi-card.green {
  background: linear-gradient(135deg, #3fbf8f, #22a06b);
}
.kpi-card.purple {
  background: linear-gradient(135deg, #8b7cf6, #6f5ce0);
}
.kpi-card.amber {
  background: linear-gradient(135deg, #f5a623, #e08a1e);
}
.kpi-card.clickable {
  cursor: pointer;
  transition: transform 0.15s;
}
.kpi-card.clickable:hover {
  transform: translateY(-2px);
}
.kpi-label {
  font-size: 12px;
  opacity: 0.9;
}
.kpi-value {
  font-size: 22px;
  font-weight: 600;
  margin: 6px 0 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.kpi-hint {
  font-size: 11px;
  opacity: 0.85;
}
.panel {
  border-radius: 8px;
  margin-bottom: 14px;
}
.panel-title {
  font-size: 14px;
  font-weight: 600;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.todo {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 6px;
  border-radius: 6px;
  cursor: pointer;
}
.todo:hover {
  background: var(--el-fill-color-light);
}
.todo-main {
  flex: 1;
  min-width: 0;
}
.todo-label {
  font-size: 13px;
}
.todo-hint {
  font-size: 11px;
  color: #909399;
}
.todo-count {
  font-size: 16px;
  font-weight: 600;
  color: #606266;
}
.todo.hot .todo-count {
  color: var(--el-color-danger);
}
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex: none;
}
.dot.blue {
  background: #4b8bf5;
}
.dot.green {
  background: #3fbf8f;
}
.dot.red {
  background: #f56c6c;
}
.cell-main {
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.cell-sub {
  font-size: 11px;
  color: #909399;
}
.quick-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.quick-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border: 1px solid var(--el-border-color);
  border-radius: 6px;
  font-size: 13px;
  cursor: pointer;
  color: #606266;
}
.quick-item:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}
</style>
