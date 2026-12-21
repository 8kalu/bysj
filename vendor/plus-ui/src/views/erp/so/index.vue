<template>
  <div class="erp-page app-container">
    <ErpPageHeader title="销售订单" />
    <el-form :model="queryParams" :inline="true" v-show="showSearch">
      <el-form-item label="订单号" prop="orderNo">
        <el-input v-model="queryParams.orderNo" placeholder="请输入订单号" clearable style="width: 180px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="客户" prop="customerId">
        <el-select v-model="queryParams.customerId" placeholder="全部" clearable filterable style="width: 200px">
          <el-option v-for="c in customers" :key="c.id" :label="c.customerName" :value="c.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="状态" prop="status">
        <el-select v-model="queryParams.status" placeholder="全部" clearable style="width: 130px">
          <el-option v-for="s in STATUS" :key="s.value" :label="s.label" :value="s.value" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button v-hasPermi="['erp:so:add']" type="primary" plain icon="Plus" @click="openCreate">新建销售订单</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button v-hasPermi="['erp:so:list']" plain icon="Refresh" @click="getList">刷新</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="list" border>
      <el-table-column label="订单号" prop="orderNo" min-width="180" show-overflow-tooltip />
      <el-table-column label="客户" min-width="160" show-overflow-tooltip>
        <template #default="{ row }">{{ customerName(row.customerId) }}</template>
      </el-table-column>
      <el-table-column label="仓库" min-width="110">
        <template #default="{ row }">{{ warehouseName(row.warehouseId) }}</template>
      </el-table-column>
      <el-table-column label="下单日期" prop="orderDate" width="110" />
      <el-table-column label="交期" prop="expectDate" width="110" />
      <el-table-column label="金额" width="120" align="right">
        <template #default="{ row }">{{ row.totalAmount ?? '-' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" prop="createTime" width="160" />
      <el-table-column label="操作" width="230" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openDetail(row)">明细</el-button>
            <el-button link type="primary" size="small" @click="openPrint(row)">打印</el-button>
            <el-button link type="primary" size="small" @click="handleExport">导出</el-button>
          <el-button
            v-if="row.status === '0'"
            v-hasPermi="['erp:so:audit']"
            link
            type="success"
            size="small"
            @click="handleAudit(row)"
          >
            审核
          </el-button>
          <el-button
            v-if="['1', '2'].includes(row.status)"
            v-hasPermi="['erp:so:close']"
            link
            type="warning"
            size="small"
            @click="handleClose(row)"
          >
            关闭
          </el-button>
          <el-button
            v-if="['1', '2'].includes(row.status)"
            v-hasPermi="['erp:shipment:add']"
            link
            type="primary"
            size="small"
            @click="openShipment(row)"
          >
            出库
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" :total="total" @pagination="getList" />

    <!-- 新建销售订单 -->
    <el-dialog v-model="createVisible" title="新建销售订单" width="900px" append-to-body :close-on-click-modal="false">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="客户" prop="customerId">
              <el-select v-model="form.customerId" placeholder="请选择客户" filterable style="width: 100%" @change="onCustomerChange">
                <el-option v-for="c in customers" :key="c.id" :label="c.customerName" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="发货仓" prop="warehouseId">
              <el-select v-model="form.warehouseId" placeholder="请选择仓库" style="width: 100%">
                <el-option v-for="w in warehouses" :key="w.id" :label="w.warehouseName" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="下单日期" prop="orderDate">
              <el-date-picker v-model="form.orderDate" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="交期" prop="expectDate">
              <el-date-picker v-model="form.expectDate" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="币种">
              <el-select v-model="form.currency" placeholder="按客户档案带出" style="width: 100%">
                <el-option v-for="c in CURRENCIES" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="汇率">
              <el-input-number v-model="form.exchangeRate" :min="0" :precision="6" :step="0.01" controls-position="right" style="width: 100%" />
              <div class="mt-1 text-xs text-gray-400">外币必填（&gt;1）｜本位币 ¥ {{ (Number(totalAmount) * (form.exchangeRate || 0)).toFixed(2) }}</div>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="备注">
              <el-input v-model="form.remark" placeholder="备注" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">订单明细</el-divider>
        <el-table :data="form.items" border size="small">
          <el-table-column label="物料" min-width="240">
            <template #default="{ row }">
              <el-select
                v-model="row.itemId"
                filterable
                remote
                reserve-keyword
                placeholder="输入编码或名称搜索"
                :remote-method="searchItems"
                :loading="itemLoading"
                style="width: 100%"
              >
                <el-option v-for="it in itemOptions" :key="it.id" :label="`${it.itemCode} ${it.itemName}`" :value="it.id" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="130">
            <template #default="{ row }">
              <el-input-number v-model="row.qty" :min="0.01" :precision="2" controls-position="right" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="单价" width="130">
            <template #default="{ row }">
              <el-input-number v-model="row.price" :min="0" :precision="2" controls-position="right" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="小计" width="110" align="right">
            <template #default="{ row }">{{ ((row.qty || 0) * (row.price || 0)).toFixed(2) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="70" align="center">
            <template #default="{ $index }">
              <el-button link type="danger" icon="Delete" @click="form.items.splice($index, 1)" />
            </template>
          </el-table-column>
        </el-table>
        <el-button class="mt8" plain icon="Plus" size="small" @click="addLine">添加明细</el-button>
        <el-button class="mt8" plain size="small" @click="openPaste">批量粘贴</el-button>
      </el-form>

      <template #footer>
        <div class="dialog-footer">
          <span class="total-tip">合计：{{ totalAmount }}</span>
          <el-button @click="createVisible = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="submitCreate">保存草稿</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 明细批量粘贴（M2-2） -->
    <el-dialog v-model="pasteVisible" title="批量粘贴明细" width="660px" append-to-body>
      <el-alert type="info" :closable="false" show-icon class="mb-2">
        从 Excel 复制明细区域直接粘贴，每行：<b>物料编码 / 数量 / 单价</b>（第 4 列期望日期对销售单忽略）。
        支持 Tab 或逗号分隔，首行表头自动跳过；出现错误行时整批不导入。
      </el-alert>
      <el-input v-model="pasteText" type="textarea" :rows="10" placeholder="SKU-001  10  5.5" />
      <div v-if="pasteErrors.length" class="mt-2 text-xs text-red-500">
        <div v-for="(e, i) in pasteErrors" :key="i">{{ e }}</div>
      </div>
      <template #footer>
        <el-button type="primary" @click="applyPaste">解析并追加</el-button>
        <el-button @click="pasteVisible = false">取 消</el-button>
      </template>
    </el-dialog>

    <!-- 明细抽屉 -->
    <el-drawer v-model="detailVisible" title="销售订单明细" size="620px">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="订单号">{{ current.orderNo }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ statusText(current.status) }}</el-descriptions-item>
        <el-descriptions-item label="客户">{{ customerName(current.customerId) }}</el-descriptions-item>
        <el-descriptions-item label="金额">{{ current.totalAmount ?? '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detailItems" border size="small" class="mt12">
        <el-table-column label="物料" min-width="180">
          <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
        </el-table-column>
        <el-table-column label="数量" prop="qty" width="90" align="right" />
        <el-table-column label="已发" prop="shippedQty" width="90" align="right" />
        <el-table-column label="单价" prop="price" width="90" align="right" />
        <el-table-column label="未发" width="90" align="right">
          <template #default="{ row }">{{ ((row.qty || 0) - (row.shippedQty || 0)).toFixed(2) }}</template>
        </el-table-column>
      </el-table>
    </el-drawer>

    <!-- 出库单创建 -->
    <el-dialog v-model="shipVisible" title="创建出库单" width="760px" append-to-body :close-on-click-modal="false">
      <el-form :model="shipForm" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="订单号">{{ current.orderNo }}</el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="出库日期" required>
              <el-date-picker v-model="shipForm.shipmentDate" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="物流渠道">
              <el-input v-model="shipForm.logisticsChannel" placeholder="如 顺丰/中通" />
            </el-form-item>
          </el-col>
          <el-col :span="16">
            <el-form-item label="物流单号">
              <el-input v-model="shipForm.trackingNo" placeholder="运单号" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-table :data="shipForm.items" border size="small">
          <el-table-column label="物料" min-width="200">
            <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
          </el-table-column>
          <el-table-column label="待发" width="90" align="right">
            <template #default="{ row }">{{ row.remain }}</template>
          </el-table-column>
          <el-table-column label="本次实发" width="150">
            <template #default="{ row }">
              <el-input-number v-model="row.realQty" :min="0" :max="row.remain" :precision="2" controls-position="right" style="width: 100%" />
            </template>
          </el-table-column>
        </el-table>
      </el-form>
      <template #footer>
        <el-button @click="shipVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitShipment">保存出库单</el-button>
      </template>
    </el-dialog>
    <DocPrint v-model="printVisible" type="so" :record="printRow" />
</div>
</template>

<script setup name="SalesOrder" lang="ts">
import DocPrint from '@/views/erp/components/DocPrint.vue';
import { download } from '@/utils/request';

const printVisible = ref(false);
const printRow = ref<any>(null);
/** 按当前筛选条件导出明细 Excel */
const handleExport = () => {
  download(
    '/erp/so/export',
    { orderNo: queryParams.orderNo ?? undefined, status: queryParams.status ?? undefined },
    `销售订单明细_${Date.now()}.xlsx`
  );
};
const openPrint = (row: any) => {
  printRow.value = row;
  printVisible.value = true;
};

import { addSo, auditSo, closeSo, listSo, listSoItems } from '@/api/erp/so';
import { listCustomer } from '@/api/erp/customer';
import { listWarehouse } from '@/api/erp/warehouse';
import { listItem } from '@/api/erp/item';
import { addShipment } from '@/api/erp/shipment';
import { parsePaste } from '@/utils/erpPaste';

const CURRENCIES = ['CNY', 'USD', 'EUR', 'JPY', 'GBP'];

const { proxy } = getCurrentInstance() as any;

const STATUS = [
  { value: '0', label: '草稿' },
  { value: '1', label: '已审核' },
  { value: '2', label: '部分发货' },
  { value: '3', label: '全部发货' },
  { value: '4', label: '已关闭' }
];

const loading = ref(false);
const saving = ref(false);
const showSearch = ref(true);
const list = ref<any[]>([]);
const total = ref(0);
const customers = ref<any[]>([]);
const warehouses = ref<any[]>([]);
const itemOptions = ref<any[]>([]);
/** 批量粘贴要按编码匹配全量物料；远程搜索的 itemOptions 只有 20 条，不能用于粘贴 */
const allItems = ref<any[]>([]);
const itemLoading = ref(false);
const itemCache = ref<Record<string, string>>({});

const queryParams = reactive<any>({ pageNum: 1, pageSize: 10, orderNo: undefined, customerId: undefined, status: undefined });

const createVisible = ref(false);
const formRef = ref();
const form = reactive<any>({
  customerId: undefined,
  warehouseId: undefined,
  orderDate: undefined,
  expectDate: undefined,
  remark: undefined,
  currency: 'CNY',
  exchangeRate: 1,
  items: []
});
const rules = {
  customerId: [{ required: true, message: '请选择客户', trigger: 'change' }],
  warehouseId: [{ required: true, message: '请选择仓库', trigger: 'change' }],
  orderDate: [{ required: true, message: '请选择下单日期', trigger: 'change' }]
};

const detailVisible = ref(false);
const detailItems = ref<any[]>([]);
const current = ref<any>({});

const shipVisible = ref(false);
const shipForm = reactive<any>({ shipmentDate: undefined, trackingNo: undefined, logisticsChannel: undefined, items: [] });

const statusText = (s: string) => STATUS.find((x) => x.value === s)?.label || s;
const statusTag = (s: string) => (s === '0' ? 'info' : s === '1' ? 'primary' : s === '2' ? 'warning' : s === '3' ? 'success' : 'danger');
const customerName = (id: any) => customers.value.find((c) => c.id === id)?.customerName || id;
const warehouseName = (id: any) => warehouses.value.find((w) => w.id === id)?.warehouseName || id;
const itemLabel = (id: any) => itemCache.value[id] || id;
const totalAmount = computed(() => form.items.reduce((s: number, i: any) => s + (i.qty || 0) * (i.price || 0), 0).toFixed(2));

async function getList() {
  loading.value = true;
  try {
    const res: any = await listSo(queryParams);
    list.value = res.data.rows;
    total.value = res.data.total;
  } finally {
    loading.value = false;
  }
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function resetQuery() {
  queryParams.orderNo = undefined;
  queryParams.customerId = undefined;
  queryParams.status = undefined;
  handleQuery();
}

async function loadOptions() {
  const [c, w, i] = await Promise.all([
    listCustomer({ pageNum: 1, pageSize: 200 }),
    listWarehouse({ pageNum: 1, pageSize: 100 }),
    listItem({ pageNum: 1, pageSize: 500 } as any)
  ]);
  customers.value = (c as any).data.rows;
  warehouses.value = (w as any).data.rows;
  allItems.value = (i as any).data?.rows || [];
  allItems.value.forEach((it) => (itemCache.value[it.id] = `${it.itemCode} ${it.itemName}`));
}

async function searchItems(keyword: string) {
  if (!keyword) return;
  itemLoading.value = true;
  try {
    const res: any = await listItem({ pageNum: 1, pageSize: 20, itemCode: keyword });
    itemOptions.value = res.data.rows;
    itemOptions.value.forEach((it) => (itemCache.value[it.id] = `${it.itemCode} ${it.itemName}`));
  } finally {
    itemLoading.value = false;
  }
}

function openCreate() {
  Object.assign(form, {
    customerId: undefined,
    warehouseId: undefined,
    orderDate: undefined,
    expectDate: undefined,
    remark: undefined,
    currency: 'CNY',
    exchangeRate: 1,
    items: []
  });
  addLine();
  createVisible.value = true;
  nextTick(() => formRef.value?.clearValidate());
}

const addLine = () => form.items.push({ itemId: undefined, qty: 1, price: 0 });

// ---- M2-2 明细批量粘贴 + M2-3 双币带出
const pasteVisible = ref(false);
const pasteText = ref('');
const pasteErrors = ref<string[]>([]);

function openPaste() {
  pasteText.value = '';
  pasteErrors.value = [];
  pasteVisible.value = true;
}

function applyPaste() {
  const result = parsePaste(pasteText.value, allItems.value);
  if (result.errors.length) {
    pasteErrors.value = result.errors;
    return;
  }
  result.rows.forEach((r) => form.items.push({ itemId: r.itemId, qty: r.qty, price: r.price }));
  pasteVisible.value = false;
  proxy?.$modal.msgSuccess(`已追加 ${result.rows.length} 行明细`);
}

/** 需求基线 §10：按客户档案带出币种，并带出该客户上次使用过的汇率 */
async function onCustomerChange(id: any) {
  if (!id) return;
  const c: any = customers.value.find((x) => String(x.id) === String(id));
  if (!c) return;
  form.currency = c.currency || 'CNY';
  if (form.currency === 'CNY') {
    form.exchangeRate = 1;
    return;
  }
  try {
    const res: any = await listSo({ pageNum: 1, pageSize: 50, customerId: id } as any);
    const rows: any[] = res.data?.rows || [];
    const last = rows
      .filter((o) => Number(o.exchangeRate) > 1)
      .toSorted((a, b) => String(b.orderDate || '').localeCompare(String(a.orderDate || '')))[0];
    if (last) form.exchangeRate = Number(last.exchangeRate);
  } catch {
    // 取不到历史值则保持手填，不阻断录单
  }
}

async function submitCreate() {
  await formRef.value.validate();
  if (form.currency !== 'CNY' && (!form.exchangeRate || Number(form.exchangeRate) <= 1)) {
    proxy?.$modal.msgWarning('外币订单请填写汇率（大于 1），否则本位币金额会算错');
    return;
  }
  const items = form.items.filter((i: any) => i.itemId);
  if (!items.length) {
    proxy?.$modal.msgWarning('请至少添加一条明细');
    return;
  }
  saving.value = true;
  try {
    await addSo({ ...form, items });
    proxy?.$modal.msgSuccess('已保存为草稿');
    createVisible.value = false;
    getList();
  } finally {
    saving.value = false;
  }
}

async function openDetail(row: any) {
  current.value = row;
  const res: any = await listSoItems(row.id);
  detailItems.value = res.data;
  res.data.forEach((it: any) => (itemCache.value[it.itemId] = itemCache.value[it.itemId] || String(it.itemId)));
  detailVisible.value = true;
}

async function handleAudit(row: any) {
  await proxy?.$modal.confirm('审核后将占用库存，确认？');
  await auditSo(row.id);
  proxy?.$modal.msgSuccess('审核成功');
  getList();
}

async function handleClose(row: any) {
  await proxy?.$modal.confirm('关闭后订单不可再出库，确认？');
  await closeSo(row.id);
  proxy?.$modal.msgSuccess('已关闭');
  getList();
}

async function openShipment(row: any) {
  current.value = row;
  const res: any = await listSoItems(row.id);
  const lines = res.data
    .map((it: any) => ({ ...it, remain: Number(it.qty) - Number(it.shippedQty || 0) }))
    .filter((it: any) => it.remain > 0);
  if (!lines.length) {
    proxy?.$modal.msgWarning('该订单已全部发完');
    return;
  }
  shipForm.shipmentDate = new Date().toISOString().slice(0, 10);
  shipForm.trackingNo = undefined;
  shipForm.logisticsChannel = undefined;
  shipForm.items = lines.map((it: any) => ({ orderItemId: it.id, itemId: it.itemId, remain: it.remain, realQty: it.remain, diffReason: undefined }));
  shipVisible.value = true;
}

async function submitShipment() {
  const items = shipForm.items.filter((i: any) => i.realQty > 0);
  if (!items.length) {
    proxy?.$modal.msgWarning('实发数量不能全为 0');
    return;
  }
  saving.value = true;
  try {
    await addShipment({
      orderId: current.value.id,
      warehouseId: current.value.warehouseId,
      shipmentDate: shipForm.shipmentDate,
      trackingNo: shipForm.trackingNo,
      logisticsChannel: shipForm.logisticsChannel,
      items: items.map((i: any) => ({ orderItemId: i.orderItemId, realQty: i.realQty, diffReason: i.diffReason }))
    });
    proxy?.$modal.msgSuccess('出库单已创建，请到「出库单」页过账');
    shipVisible.value = false;
    getList();
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  await loadOptions();
  getList();
});

defineExpose({ getList });
</script>

<style scoped>
.mt8 {
  margin-top: 8px;
}
.mt12 {
  margin-top: 12px;
}
.total-tip {
  margin-right: 16px;
  font-weight: 600;
  color: var(--el-color-danger);
}
.dialog-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
}
</style>
