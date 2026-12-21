<template>
  <div class="erp-page app-container">
    <ErpPageHeader title="库存流水" description="核对入库、出库、调拨和红冲的库存变动" />
    <el-form :model="queryParams" :inline="true" v-show="showSearch" label-width="72px">
      <el-form-item label="物料">
        <el-select
          v-model="queryParams.itemId"
          filterable
          remote
          clearable
          reserve-keyword
          placeholder="编码或名称"
          :remote-method="searchItems"
          :loading="itemLoading"
          style="width: 210px"
        >
          <el-option v-for="it in itemOptions" :key="it.id" :label="`${it.itemCode} ${it.itemName}`" :value="it.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="仓库">
        <el-select v-model="queryParams.warehouseId" placeholder="全部" clearable style="width: 150px">
          <el-option v-for="w in warehouses" :key="w.id" :label="w.warehouseName" :value="w.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="类型">
        <el-select v-model="queryParams.bizType" placeholder="全部" clearable style="width: 130px">
          <el-option v-for="b in BIZ_TYPES" :key="b.value" :label="b.label" :value="b.value" />
        </el-select>
      </el-form-item>
      <el-form-item label="单号">
        <el-input v-model="queryParams.bizNo" placeholder="采购/入库/出库单号" clearable style="width: 190px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="日期">
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          range-separator="至"
          start-placeholder="开始"
          end-placeholder="结束"
          style="width: 240px"
        />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button plain icon="Refresh" @click="getList">刷新</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="list" border>
      <el-table-column label="时间" prop="createTime" width="160" />
      <el-table-column label="物料" min-width="180" show-overflow-tooltip>
        <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
      </el-table-column>
      <el-table-column label="仓库" width="110">
        <template #default="{ row }">{{ warehouseName(row.warehouseId) }}</template>
      </el-table-column>
      <el-table-column label="业务类型" width="110" align="center">
        <template #default="{ row }">
          <el-tag :type="bizTag(row.bizType)" size="small">{{ bizLabel(row.bizType) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="单号" prop="bizNo" min-width="170" show-overflow-tooltip />
      <el-table-column label="库存变动" width="105" align="right">
        <template #default="{ row }">
          <span :class="qtyClass(row.changeQty)">{{ signed(row.changeQty) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="锁定变动" width="105" align="right">
        <template #default="{ row }">
          <span :class="qtyClass(row.changeLocked)">{{ signed(row.changeLocked) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="库存前→后" width="150" align="center">
        <template #default="{ row }">{{ num(row.beforeQty) }} → {{ num(row.afterQty) }}</template>
      </el-table-column>
      <el-table-column label="锁定前→后" width="150" align="center">
        <template #default="{ row }">
          {{ num(row.beforeLocked) }} → {{ num((row.beforeLocked || 0) + (row.changeLocked || 0)) }}
        </template>
      </el-table-column>
      <el-table-column label="操作人" width="100" align="center">
        <template #default="{ row }">{{ userLabel(row.operatorId) }}</template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" :total="total" @pagination="getList" />
  </div>
</template>

<script setup name="StockLog" lang="ts">
import { listStockLog } from '@/api/erp/stockLog';
import { listWarehouse } from '@/api/erp/warehouse';
import { listItem } from '@/api/erp/item';
import { listUser } from '@/api/system/user';

const { proxy } = getCurrentInstance() as any;

const BIZ_TYPES = [
  { value: 'PURCHASE_IN', label: '采购入库' },
  { value: 'SALE_OUT', label: '销售出库' },
  { value: 'SALE_RESERVE', label: '销售锁定' },
  { value: 'SALE_RELEASE', label: '销售释放' },
  { value: 'ADJUST', label: '库存调整' },
  { value: 'TRANSFER_IN', label: '调拨入' },
  { value: 'TRANSFER_OUT', label: '调拨出' },
  { value: 'RETURN_IN', label: '退货入库' },
  { value: 'PURCHASE_REVERSE', label: '采购红冲' },
  { value: 'SALE_REVERSE', label: '销售红冲' },
  { value: 'TRANSFER_REVERSE', label: '调拨红冲' }
];

const loading = ref(false);
const showSearch = ref(true);
const list = ref<any[]>([]);
const total = ref(0);
const warehouses = ref<any[]>([]);
const itemOptions = ref<any[]>([]);
const itemLoading = ref(false);
const dateRange = ref<any>([]);
const itemCache = ref<Record<string, string>>({});
const userCache = ref<Record<string, string>>({});

const queryParams = reactive<any>({ pageNum: 1, pageSize: 10, itemId: undefined, warehouseId: undefined, bizType: undefined, bizNo: undefined });

const bizLabel = (t: string) => BIZ_TYPES.find((b) => b.value === t)?.label || t;
const bizTag = (t: string) =>
  ({ PURCHASE_IN: 'success', SALE_OUT: 'warning', SALE_RESERVE: 'primary', SALE_RELEASE: 'info' } as any)[t] || 'info';
const itemLabel = (id: any) => itemCache.value[id] || id;
const warehouseName = (id: any) => warehouses.value.find((w) => w.id === id)?.warehouseName || id;
const userLabel = (id: any) => (id == null ? '-' : userCache.value[id] || `#${id}`);
const num = (v: any) => (v == null ? '-' : Number(v).toFixed(2));
const signed = (v: any) => {
  const n = Number(v || 0);
  if (n === 0) return '0.00';
  return (n > 0 ? '+' : '') + n.toFixed(2);
};
const qtyClass = (v: any) => {
  const n = Number(v || 0);
  return n > 0 ? 'up' : n < 0 ? 'down' : 'zero';
};

async function getList() {
  loading.value = true;
  try {
    const params = { ...queryParams };
    params.beginTime = dateRange.value?.[0];
    params.endTime = dateRange.value?.[1];
    const res: any = await listStockLog(params);
    list.value = res.data.rows;
    total.value = res.data.total;
    await ensureNames();
  } finally {
    loading.value = false;
  }
}

/** 物料名、操作人名按需补齐（一次拉一页够用） */
async function ensureNames() {
  const itemIds = list.value.map((r) => r.itemId).filter((id) => !itemCache.value[id]);
  if (itemIds.length) {
    const res: any = await listItem({ pageNum: 1, pageSize: 200 });
    res.data.rows.forEach((it: any) => (itemCache.value[it.id] = `${it.itemCode} ${it.itemName}`));
  }
  const userIds = list.value.map((r) => r.operatorId).filter((id) => id != null && !userCache.value[id]);
  if (userIds.length) {
    try {
      const res: any = await listUser({ pageNum: 1, pageSize: 200 });
      res.data.rows.forEach((u: any) => (userCache.value[u.userId] = u.userName || u.nickName));
    } catch {
      /* 没有用户查询权限时静默降级为显示 ID */
    }
  }
}

async function searchItems(keyword: string) {
  if (!keyword) return;
  itemLoading.value = true;
  try {
    const res: any = await listItem({ pageNum: 1, pageSize: 20, itemCode: keyword });
    itemOptions.value = res.data.rows;
    itemOptions.value.forEach((it: any) => (itemCache.value[it.id] = `${it.itemCode} ${it.itemName}`));
  } finally {
    itemLoading.value = false;
  }
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function resetQuery() {
  queryParams.itemId = undefined;
  queryParams.warehouseId = undefined;
  queryParams.bizType = undefined;
  queryParams.bizNo = undefined;
  dateRange.value = [];
  handleQuery();
}

onMounted(async () => {
  const w: any = await listWarehouse({ pageNum: 1, pageSize: 100 });
  warehouses.value = w.data.rows;
  getList();
});

defineExpose({ getList });
</script>

<style scoped>
.up {
  color: var(--el-color-success);
  font-weight: 600;
}
.down {
  color: var(--el-color-danger);
  font-weight: 600;
}
.zero {
  color: #909399;
}
</style>
