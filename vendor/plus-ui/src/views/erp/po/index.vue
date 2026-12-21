<template>
  <div class="erp-page p-2 page-shell erp-po-page">
    <ErpPageHeader title="采购订单" />
    <!-- 筛选 -->
    <el-card shadow="hover" class="search-panel">
      <template #header>
        <div class="panel-heading"><h3>筛选条件</h3></div>
      </template>
      <el-form :inline="true" :model="queryParams" class="query-form">
        <el-form-item label="订单号">
          <el-input v-model="queryParams.orderNo" placeholder="请输入订单号" clearable @keyup.enter="handleQuery" />
        </el-form-item>
        <el-form-item label="供应商">
          <el-select v-model="queryParams.supplierId" placeholder="全部" clearable filterable style="width: 200px">
            <el-option v-for="s in supplierOptions" :key="s.id" :label="s.supplierName" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="queryParams.status" placeholder="全部" clearable style="width: 140px">
            <el-option v-for="(cfg, code) in STATUS_MAP" :key="code" :label="cfg.label" :value="code" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
          <el-button icon="Refresh" @click="resetQuery">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 列表 -->
    <el-card shadow="hover" class="table-panel">
      <template #header>
        <div class="toolbar-shell">
          <div class="table-heading"><h3>订单列表</h3></div>
          <div class="toolbar-actions">
            <el-button type="primary" plain icon="Plus" v-hasPermi="['erp:po:add']" @click="handleAdd">新建采购单</el-button>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" border :data="orderList">
        <el-table-column label="订单号" prop="orderNo" min-width="180" show-overflow-tooltip />
        <el-table-column label="供应商" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ supplierName(row.supplierId) }}</template>
        </el-table-column>
        <el-table-column label="下单日期" width="115" align="center">
          <template #default="{ row }">{{ day(row.orderDate) }}</template>
        </el-table-column>
        <el-table-column label="期望到货" width="115" align="center">
          <template #default="{ row }">{{ day(row.expectDate) }}</template>
        </el-table-column>
        <el-table-column label="数量" prop="totalQty" width="100" align="right" />
        <el-table-column label="金额" width="150" align="right">
          <template #default="{ row }">{{ row.currency }} {{ money(row.totalAmount) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="statusCfg(row.status).tag">{{ statusCfg(row.status).label }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showDetail(row as PoOrderVO)">明细</el-button>
            <el-button link type="primary" size="small" @click="openPrint(row)">打印</el-button>
            <el-button link type="primary" size="small" @click="handleExport">导出</el-button>
            <el-button v-if="row.status === '0'" link type="success" v-hasPermi="['erp:po:audit']" @click="handleAudit(row as PoOrderVO)">
              审核
            </el-button>
            <el-button v-if="row.status !== '4'" link type="warning" v-hasPermi="['erp:po:close']" @click="handleClose(row as PoOrderVO)">
              关闭
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="queryParams.pageNum"
        v-model:page-size="queryParams.pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next, jumper"
        class="mt-4"
        @size-change="getList"
        @current-change="getList"
      />
    </el-card>

    <!-- 新建 -->
    <el-dialog v-model="dialogVisible" title="新建采购订单" width="980px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="供应商" prop="supplierId">
              <el-select v-model="form.supplierId" placeholder="请选择供应商" filterable style="width: 100%" @change="onSupplierChange">
                <el-option v-for="s in supplierOptions" :key="s.id" :label="s.supplierName" :value="s.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="币种">
              <el-select v-model="form.currency" placeholder="默认取供应商币种" clearable style="width: 100%">
                <el-option v-for="c in CURRENCIES" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="下单日期" prop="orderDate">
              <el-date-picker v-model="form.orderDate" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="期望到货">
              <el-date-picker v-model="form.expectDate" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="汇率">
              <el-input-number v-model="form.exchangeRate" :min="0" :precision="6" :step="0.01" controls-position="right" style="width: 100%" />
              <div class="mt-1 text-xs text-gray-400">
                外币必填（&gt;1）｜本位币合计 ¥ {{ money(formTotal * (form.exchangeRate || 0)) }}
              </div>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="选填" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <el-divider content-position="left">订单明细</el-divider>

      <el-table :data="form.items" border size="small">
        <el-table-column label="物料" min-width="240">
          <template #default="{ row }">
            <el-select v-model="row.itemId" filterable placeholder="选择物料" style="width: 100%">
              <el-option
                v-for="it in itemOptions"
                :key="it.id"
                :label="`${it.itemCode} ${it.itemName}`"
                :value="it.id"
              />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="数量" width="140">
          <template #default="{ row }">
            <el-input-number v-model="row.qty" :min="0.0001" :precision="4" controls-position="right" style="width: 100%" />
          </template>
        </el-table-column>
        <el-table-column label="单价" width="140">
          <template #default="{ row }">
            <el-input-number v-model="row.price" :min="0" :precision="4" controls-position="right" style="width: 100%" />
          </template>
        </el-table-column>
        <el-table-column label="金额" width="130" align="right">
          <template #default="{ row }">{{ money((row.qty || 0) * (row.price || 0)) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80" align="center">
          <template #default="{ $index }">
            <el-button link type="danger" @click="removeItem($index)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="mt-2">
        <el-button plain icon="Plus" @click="addItem">添加明细</el-button>
        <el-button plain @click="openPaste">批量粘贴</el-button>
        <span class="ml-4 text-gray-500">合计：{{ money(formTotal) }}</span>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <el-button type="primary" :loading="submitting" @click="submitForm">保 存</el-button>
          <el-button @click="dialogVisible = false">取 消</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 明细批量粘贴（M2-2）：只做粘贴，不做 Excel 文件导入 -->
    <el-dialog v-model="pasteVisible" title="批量粘贴明细" width="660px" append-to-body>
      <el-alert type="info" :closable="false" show-icon class="mb-2">
        从 Excel 复制明细区域直接粘贴，每行：<b>物料编码 / 数量 / 单价 / 期望日期(可选)</b>。
        支持 Tab 或逗号分隔，首行表头自动跳过；出现错误行时整批不导入。
      </el-alert>
      <el-input v-model="pasteText" type="textarea" :rows="10" placeholder="SKU-001  10  5.5  2026-11-20" />
      <div v-if="pasteErrors.length" class="mt-2 text-xs text-red-500">
        <div v-for="(e, i) in pasteErrors" :key="i">{{ e }}</div>
      </div>
      <template #footer>
        <el-button type="primary" @click="applyPaste">解析并追加</el-button>
        <el-button @click="pasteVisible = false">取 消</el-button>
      </template>
    </el-dialog>

    <!-- 明细抽屉 -->
    <el-drawer v-model="drawerVisible" :title="`订单明细 - ${currentOrder?.orderNo || ''}`" size="820px">
      <el-descriptions :column="2" border class="mb-4">
        <el-descriptions-item label="供应商">{{ supplierName(currentOrder?.supplierId) }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusCfg(currentOrder?.status).tag">{{ statusCfg(currentOrder?.status).label }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="下单日期">{{ day(currentOrder?.orderDate) }}</el-descriptions-item>
        <el-descriptions-item label="期望到货">{{ day(currentOrder?.expectDate) }}</el-descriptions-item>
        <el-descriptions-item label="金额">
          {{ currentOrder?.currency }} {{ money(currentOrder?.totalAmount) }}
        </el-descriptions-item>
        <el-descriptions-item label="备注">{{ currentOrder?.remark || '-' }}</el-descriptions-item>
      </el-descriptions>

      <el-table v-loading="detailLoading" border :data="detailItems" size="small">
        <el-table-column label="行号" prop="lineNo" width="70" align="center" />
        <el-table-column label="物料" min-width="200">
          <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
        </el-table-column>
        <el-table-column label="数量" prop="qty" width="100" align="right" />
        <el-table-column label="已入库" width="110" align="right">
          <template #default="{ row }">
            <span :class="{ 'text-green-600': Number(row.receivedQty) >= Number(row.qty) }">{{ row.receivedQty }}</span>
          </template>
        </el-table-column>
        <el-table-column label="单价" prop="price" width="110" align="right" />
        <el-table-column label="金额" width="120" align="right">
          <template #default="{ row }">{{ money(row.amount) }}</template>
        </el-table-column>
      </el-table>
    </el-drawer>
    <DocPrint v-model="printVisible" type="po" :record="printRow" />
</div>
</template>

<script setup name="Po" lang="ts">
import DocPrint from '@/views/erp/components/DocPrint.vue';
import { download } from '@/utils/request';

const printVisible = ref(false);
const printRow = ref<any>(null);
/** 按当前筛选条件导出明细 Excel */
const handleExport = () => {
  download(
    '/erp/po/export',
    { orderNo: queryParams.orderNo ?? undefined, status: queryParams.status ?? undefined },
    `采购订单明细_${Date.now()}.xlsx`
  );
};
const openPrint = (row: any) => {
  printRow.value = row;
  printVisible.value = true;
};

import { addPo, auditPo, closePo, listPo, listPoItems } from '@/api/erp/po';
import type { PoOrderForm, PoOrderItemForm, PoOrderItemVO, PoOrderQuery, PoOrderVO } from '@/api/erp/po/types';
import { listItem } from '@/api/erp/item';
import { listSupplier } from '@/api/erp/supplier';
import { parsePaste } from '@/utils/erpPaste';
import type { ItemVO } from '@/api/erp/item/types';
import type { SupplierVO } from '@/api/erp/supplier/types';

const { proxy } = getCurrentInstance() as ComponentInternalInstance;

const STATUS_MAP: Record<string, { label: string; tag: any }> = {
  '0': { label: '草稿', tag: 'info' },
  '1': { label: '已审核', tag: 'primary' },
  '2': { label: '部分入库', tag: 'warning' },
  '3': { label: '全部入库', tag: 'success' },
  '4': { label: '已关闭', tag: 'danger' }
};
const CURRENCIES = ['CNY', 'USD', 'EUR', 'JPY', 'GBP'];

const loading = ref(false);
const detailLoading = ref(false);
const submitting = ref(false);
const orderList = ref<PoOrderVO[]>([]);
const total = ref(0);
const supplierOptions = ref<SupplierVO[]>([]);
const itemOptions = ref<ItemVO[]>([]);

const route = useRoute();
const filterOrderNo = () => typeof route.query.orderNo === 'string' ? route.query.orderNo : undefined;

const queryParams = reactive<PoOrderQuery>({
  pageNum: 1,
  pageSize: 10,
  orderNo: filterOrderNo(),
  supplierId: undefined,
  status: undefined
});

const dialogVisible = ref(false);
const drawerVisible = ref(false);
const currentOrder = ref<PoOrderVO | null>(null);
const detailItems = ref<PoOrderItemVO[]>([]);
const formRef = ref();

const form = reactive<PoOrderForm>({
  supplierId: undefined,
  orderDate: undefined,
  expectDate: undefined,
  currency: 'CNY',
  exchangeRate: 1,
  remark: '',
  items: []
});

const rules = {
  supplierId: [{ required: true, message: '请选择供应商', trigger: 'change' }],
  orderDate: [{ required: true, message: '请选择下单日期', trigger: 'change' }]
};

const formTotal = computed(() => form.items.reduce((sum, it) => sum + (it.qty || 0) * (it.price || 0), 0));

const money = (v: any) => (v === null || v === undefined || v === '' ? '-' : Number(v).toFixed(2));
const day = (v?: string) => (v ? String(v).slice(0, 10) : '-');
const statusCfg = (code?: string) => STATUS_MAP[code || '0'] || { label: code || '-', tag: 'info' };
const supplierName = (id?: string | number) =>
  supplierOptions.value.find((s) => String(s.id) === String(id))?.supplierName || (id ? `#${id}` : '-');
const itemLabel = (id?: string | number) => {
  const it = itemOptions.value.find((x) => String(x.id) === String(id));
  return it ? `${it.itemCode} ${it.itemName}` : id ? `#${id}` : '-';
};

async function getList() {
  loading.value = true;
  try {
    const res: any = await listPo(queryParams);
    orderList.value = res.data?.rows || [];
    total.value = res.data?.total || 0;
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
  queryParams.supplierId = undefined;
  queryParams.status = undefined;
  queryParams.pageNum = 1;
  getList();
}

function addItem() {
  form.items.push({ itemId: undefined, qty: 1, price: 0, expectDate: undefined });
}

function removeItem(index: number) {
  form.items.splice(index, 1);
}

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
  const result = parsePaste(pasteText.value, itemOptions.value as any);
  if (result.errors.length) {
    pasteErrors.value = result.errors;
    return;
  }
  result.rows.forEach((r) => {
    form.items.push({ itemId: r.itemId, qty: r.qty, price: r.price, expectDate: r.expectDate } as any);
  });
  pasteVisible.value = false;
  proxy?.$modal.msgSuccess(`已追加 ${result.rows.length} 行明细`);
}

/** 需求基线 §10：按供应商档案带出币种，并带出该供应商上次使用过的汇率 */
async function onSupplierChange(id: any) {
  if (!id) return;
  const s: any = supplierOptions.value.find((x) => String(x.id) === String(id));
  if (!s) return;
  form.currency = s.currency || 'CNY';
  if (form.currency === 'CNY') {
    form.exchangeRate = 1;
    return;
  }
  try {
    const res: any = await listPo({ pageNum: 1, pageSize: 50, supplierId: id } as any);
    const rows: any[] = res.data?.rows || [];
    const last = rows
      .filter((o) => Number(o.exchangeRate) > 1)
      .toSorted((a, b) => String(b.orderDate || '').localeCompare(String(a.orderDate || '')))[0];
    if (last) form.exchangeRate = Number(last.exchangeRate);
  } catch {
    // 取不到历史值则保持手填，不阻断录单
  }
}

function resetForm() {
  form.supplierId = undefined;
  form.orderDate = new Date().toISOString().slice(0, 10);
  form.expectDate = undefined;
  form.currency = 'CNY';
  form.exchangeRate = 1;
  form.remark = '';
  form.items = [];
  addItem();
  formRef.value?.clearValidate?.();
}

function handleAdd() {
  resetForm();
  dialogVisible.value = true;
}

async function submitForm() {
  await formRef.value?.validate();
  if (form.currency !== 'CNY' && (!form.exchangeRate || Number(form.exchangeRate) <= 1)) {
    proxy?.$modal.msgWarning('外币订单请填写汇率（大于 1），否则本位币金额会算错');
    return;
  }
  const items = form.items.filter((it) => it.itemId && it.qty && it.qty > 0);
  if (items.length === 0) {
    proxy?.$modal.msgWarning('请至少填写一条有效明细');
    return;
  }
  submitting.value = true;
  try {
    await addPo({ ...form, items });
    proxy?.$modal.msgSuccess('创建成功，状态为草稿');
    dialogVisible.value = false;
    getList();
  } finally {
    submitting.value = false;
  }
}

async function handleAudit(row: PoOrderVO) {
  await proxy?.$modal.confirm(`确认审核订单 ${row.orderNo}？审核后不可再编辑。`);
  await auditPo(row.id);
  proxy?.$modal.msgSuccess('审核通过');
  getList();
}

async function handleClose(row: PoOrderVO) {
  await proxy?.$modal.confirm(`确认关闭订单 ${row.orderNo}？`);
  await closePo(row.id);
  proxy?.$modal.msgSuccess('订单已关闭');
  getList();
}

async function showDetail(row: PoOrderVO) {
  currentOrder.value = row;
  drawerVisible.value = true;
  detailLoading.value = true;
  try {
    const res: any = await listPoItems(row.id);
    detailItems.value = res.data || [];
  } finally {
    detailLoading.value = false;
  }
}

async function loadOptions() {
  const [sup, item] = await Promise.all([
    listSupplier({ pageNum: 1, pageSize: 200 } as any),
    listItem({ pageNum: 1, pageSize: 500 } as any)
  ]);
  supplierOptions.value = (sup as any).data?.rows || [];
  itemOptions.value = (item as any).data?.rows || [];
}

watch(() => route.query.orderNo, () => {
  if (route.path !== '/erp/po') return;
  queryParams.orderNo = filterOrderNo();
  handleQuery();
});

onMounted(async () => {
  await loadOptions();
  await getList();
});
</script>
