<template>
  <div class="erp-page app-container transfer-page">
    <ErpPageHeader title="库存调拨" description="草稿过账后会同步更新两个仓库的余额与流水" />
    <div class="title-bar">
      <span class="tip">两仓一进一出、同一事务；草稿不动库存；红冲后两仓库存回到过账前</span>
    </div>

    <el-form :model="queryParams" :inline="true" v-show="showSearch" @submit.prevent>
      <el-form-item label="调拨单号" prop="transferNo">
        <el-input v-model="queryParams.transferNo" placeholder="请输入单号" clearable style="width: 190px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="源仓">
        <el-select v-model="queryParams.fromWarehouseId" clearable filterable placeholder="全部" style="width: 160px">
          <el-option v-for="w in warehouses" :key="w.id" :label="w.warehouseName" :value="w.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="目标仓">
        <el-select v-model="queryParams.toWarehouseId" clearable filterable placeholder="全部" style="width: 160px">
          <el-option v-for="w in warehouses" :key="w.id" :label="w.warehouseName" :value="w.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="状态">
        <el-select v-model="queryParams.status" placeholder="全部" clearable style="width: 130px">
          <el-option label="草稿" value="0" />
          <el-option label="已过账" value="1" />
          <el-option label="已红冲" value="2" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button v-hasPermi="['erp:transfer:add']" type="primary" plain icon="Plus" @click="openCreate">新建调拨单</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button v-hasPermi="['erp:transfer:export']" plain icon="Download" @click="handleExport">导出 Excel</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button plain icon="Printer" @click="handlePrint">打印</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button plain icon="Refresh" @click="getList">刷新</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="list" border>
      <el-table-column label="调拨单号" prop="transferNo" min-width="185" show-overflow-tooltip />
      <el-table-column label="源仓" min-width="120">
        <template #default="{ row }">{{ warehouseName(row.fromWarehouseId) }}</template>
      </el-table-column>
      <el-table-column label="目标仓" min-width="120">
        <template #default="{ row }">{{ warehouseName(row.toWarehouseId) }}</template>
      </el-table-column>
      <el-table-column label="调拨日期" width="115" align="center">
        <template #default="{ row }">{{ day(row.transferDate) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="95" align="center">
        <template #default="{ row }">
          <el-tag :type="docStatusType(row.status)" size="small">{{ docStatusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="过账时间" prop="postTime" width="165" />
      <el-table-column label="备注" prop="remark" min-width="150" show-overflow-tooltip />
      <el-table-column label="操作" width="190" fixed="right">
        <template #default="{ row }">
          <el-button v-hasPermi="['erp:transfer:query']" link type="primary" size="small" @click="openDetail(row)">明细</el-button>
          <el-button v-if="row.status === '0'" v-hasPermi="['erp:transfer:post']" link type="success" size="small" @click="handlePost(row)">
            过账
          </el-button>
          <el-button v-if="row.status === '1'" v-hasPermi="['erp:transfer:reverse']" link type="danger" size="small" @click="openReverse(row)">
            红冲
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" :total="total" @pagination="getList" />

    <!-- 新建调拨单：草稿，不动库存 -->
    <el-dialog v-model="createVisible" title="新建调拨单" width="860px" append-to-body :close-on-click-modal="false">
      <el-form :model="form" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="源仓" required>
              <el-select v-model="form.fromWarehouseId" filterable placeholder="调出仓库" style="width: 100%">
                <el-option v-for="w in warehouses" :key="w.id" :label="w.warehouseName" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="目标仓" required>
              <el-select v-model="form.toWarehouseId" filterable placeholder="调入仓库" style="width: 100%">
                <el-option v-for="w in warehouses" :key="w.id" :label="w.warehouseName" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="调拨日期" required>
              <el-date-picker v-model="form.transferDate" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="备注">
          <el-input v-model="form.remark" placeholder="选填，例如：海外仓补货" />
        </el-form-item>

        <div class="items-bar">
          <el-button plain icon="Plus" @click="addLine">添加明细</el-button>
          <el-button plain @click="openPaste">批量粘贴</el-button>
          <span class="ml-4 text-gray-500">合计数量：{{ totalQty }}</span>
        </div>
        <el-table :data="form.items" border size="small">
          <el-table-column label="物料" min-width="240">
            <template #default="{ row }">
              <el-select v-model="row.itemId" filterable placeholder="选择物料" style="width: 100%">
                <el-option v-for="i in itemOptions" :key="i.id" :label="`${i.itemCode} ${i.itemName}`" :value="i.id" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="180">
            <template #default="{ row }">
              <el-input-number v-model="row.qty" :min="0.0001" :precision="4" controls-position="right" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="80" align="center">
            <template #default="{ $index }">
              <el-button link type="danger" size="small" @click="form.items.splice($index, 1)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="!form.items.length" class="empty-tip">请添加明细，或从 Excel 复制「物料编码 / 数量」两列批量粘贴</div>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCreate">保存草稿</el-button>
      </template>
    </el-dialog>

    <!-- 明细批量粘贴（M2-05：两列，不做 Excel 文件导入） -->
    <el-dialog v-model="pasteVisible" title="批量粘贴调拨明细" width="660px" append-to-body>
      <el-alert type="info" :closable="false" show-icon class="mb-2">
        从 Excel 复制明细区域直接粘贴，每行：<b>物料编码 / 数量</b>。支持 Tab 或逗号分隔，
        首行表头自动跳过；带单价的第三列会被忽略；出现错误行时整批不导入。
      </el-alert>
      <el-input v-model="pasteText" type="textarea" :rows="10" placeholder="SKU-001  10&#10;SKU-002  20" />
      <div v-if="pasteErrors.length" class="mt-2 text-xs text-red-500">
        <div v-for="(e, i) in pasteErrors" :key="i">{{ e }}</div>
      </div>
      <template #footer>
        <el-button type="primary" @click="applyPaste">解析并追加</el-button>
        <el-button @click="pasteVisible = false">取消</el-button>
      </template>
    </el-dialog>

    <!-- 明细抽屉 -->
    <el-drawer v-model="detailVisible" :title="`调拨明细 - ${current?.transferNo || ''}`" size="640px">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="状态">{{ docStatusText(current?.status) }}</el-descriptions-item>
        <el-descriptions-item label="调拨日期">{{ day(current?.transferDate) }}</el-descriptions-item>
        <el-descriptions-item label="源仓">{{ warehouseName(current?.fromWarehouseId) }}</el-descriptions-item>
        <el-descriptions-item label="目标仓">{{ warehouseName(current?.toWarehouseId) }}</el-descriptions-item>
        <el-descriptions-item label="备注">{{ current?.remark || '-' }}</el-descriptions-item>
        <el-descriptions-item label="红冲说明">{{ current?.reverseReason || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detailItems" border size="small" class="mt12">
        <el-table-column label="物料" min-width="200">
          <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
        </el-table-column>
        <el-table-column label="数量" prop="qty" width="110" align="right" />
      </el-table>
    </el-drawer>

    <!-- 红冲：整单、不可逆，必填原因分类 + 说明 -->
    <el-dialog v-model="reverseVisible" title="红冲调拨单" width="480px" append-to-body :close-on-click-modal="false">
      <el-alert type="warning" :closable="false" show-icon title="红冲不可撤销" description="源仓将回补、目标仓将扣回，原单置为「已红冲」并留痕。" />
      <el-form :model="reverseForm" label-width="90px" class="mt12">
        <el-form-item label="单据号">
          <span>{{ reverseRow?.transferNo }}</span>
        </el-form-item>
        <el-form-item label="原因分类" required>
          <el-select v-model="reverseForm.reverseType" style="width: 100%">
            <el-option label="纠正错误" value="MISTAKE" />
            <el-option label="退回" value="RETURN" />
          </el-select>
        </el-form-item>
        <el-form-item label="原因说明" required>
          <el-input v-model="reverseForm.reason" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="至少 2 个字，说明为什么红冲" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="reverseVisible = false">取消</el-button>
        <el-button type="danger" :loading="reversing" :disabled="reverseForm.reason.trim().length < 2" @click="submitReverse">确认红冲</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="InvTransfer" lang="ts">
import { ElMessage } from 'element-plus';
import { addTransfer, exportTransfer, listTransfer, listTransferItems, postTransfer, reverseTransfer } from '@/api/erp/transfer';
import { listItem } from '@/api/erp/item';
import { listWarehouse } from '@/api/erp/warehouse';
import { parseTransferPaste } from '@/utils/erpPaste';

const { proxy } = getCurrentInstance() as any;

const STATUS: Record<string, string> = { '0': '草稿', '1': '已过账', '2': '已红冲' };
const docStatusText = (s: string) => STATUS[s] || s || '-';
const docStatusType = (s: string) => (s === '1' ? 'success' : s === '2' ? 'danger' : 'info');

const today = new Date();
const todayStr = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;

const loading = ref(false);
const showSearch = ref(true);
const list = ref<any[]>([]);
const total = ref(0);
const warehouses = ref<any[]>([]);
const itemOptions = ref<any[]>([]);
const queryParams = reactive<any>({
  pageNum: 1,
  pageSize: 10,
  transferNo: undefined,
  fromWarehouseId: undefined,
  toWarehouseId: undefined,
  status: undefined
});

const createVisible = ref(false);
const saving = ref(false);
const form = reactive<any>({
  fromWarehouseId: undefined,
  toWarehouseId: undefined,
  transferDate: todayStr,
  remark: '',
  items: []
});
const totalQty = computed(() => form.items.reduce((s: number, r: any) => s + Number(r.qty || 0), 0));

const pasteVisible = ref(false);
const pasteText = ref('');
const pasteErrors = ref<string[]>([]);

const detailVisible = ref(false);
const current = ref<any>(null);
const detailItems = ref<any[]>([]);

const reverseVisible = ref(false);
const reversing = ref(false);
const reverseRow = ref<any>(null);
const reverseForm = reactive<{ reverseType: 'MISTAKE' | 'RETURN'; reason: string }>({ reverseType: 'MISTAKE', reason: '' });

const day = (v: any) => {
  if (!v) return '-';
  if (typeof v === 'number') return new Date(v).toISOString().slice(0, 10);
  return String(v).slice(0, 10);
};
const warehouseName = (id: any) => warehouses.value.find((w) => String(w.id) === String(id))?.warehouseName || id || '-';
const itemLabel = (id: any) => {
  const it = itemOptions.value.find((i) => String(i.id) === String(id));
  return it ? `${it.itemCode} ${it.itemName}` : id;
};

async function loadOptions() {
  const [w, i]: any = await Promise.all([
    listWarehouse({ pageNum: 1, pageSize: 200 }),
    listItem({ pageNum: 1, pageSize: 500 })
  ]);
  warehouses.value = w.data?.rows || [];
  itemOptions.value = i.data?.rows || [];
}

async function getList() {
  loading.value = true;
  try {
    const res: any = await listTransfer(queryParams);
    list.value = res.data?.rows || [];
    total.value = Number(res.data?.total || 0);
  } finally {
    loading.value = false;
  }
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function resetQuery() {
  queryParams.transferNo = undefined;
  queryParams.fromWarehouseId = undefined;
  queryParams.toWarehouseId = undefined;
  queryParams.status = undefined;
  handleQuery();
}

function openCreate() {
  form.fromWarehouseId = undefined;
  form.toWarehouseId = undefined;
  form.transferDate = todayStr;
  form.remark = '';
  form.items = [];
  addLine();
  createVisible.value = true;
}

function addLine() {
  form.items.push({ itemId: undefined, qty: 1 });
}

function openPaste() {
  pasteText.value = '';
  pasteErrors.value = [];
  pasteVisible.value = true;
}

function applyPaste() {
  const result = parseTransferPaste(pasteText.value, itemOptions.value as any);
  if (result.errors.length) {
    pasteErrors.value = result.errors;
    return;
  }
  result.rows.forEach((r) => {
    const exist = form.items.find((x: any) => x.itemId !== undefined && String(x.itemId) === String(r.itemId));
    if (exist) {
      exist.qty = Number(exist.qty || 0) + r.qty;
    } else {
      form.items.push({ itemId: r.itemId, qty: r.qty });
    }
  });
  // 粘进来的第一行若是初始空行，清掉它
  form.items = form.items.filter((x: any) => x.itemId !== undefined);
  pasteVisible.value = false;
  proxy?.$modal.msgSuccess(`已追加 ${result.rows.length} 行调拨明细`);
}

async function submitCreate() {
  if (!form.fromWarehouseId || !form.toWarehouseId) {
    ElMessage.warning('请选择源仓和目标仓');
    return;
  }
  if (String(form.fromWarehouseId) === String(form.toWarehouseId)) {
    ElMessage.warning('源仓和目标仓不能相同');
    return;
  }
  if (!form.transferDate) {
    ElMessage.warning('请选择调拨日期');
    return;
  }
  const items = form.items.filter((x: any) => x.itemId !== undefined && Number(x.qty) > 0);
  if (!items.length) {
    ElMessage.warning('请至少填写一条有效明细（物料 + 数量 > 0）');
    return;
  }
  saving.value = true;
  try {
    const res: any = await addTransfer({
      fromWarehouseId: form.fromWarehouseId,
      toWarehouseId: form.toWarehouseId,
      transferDate: form.transferDate,
      remark: form.remark,
      items: items.map((x: any) => ({ itemId: x.itemId, qty: Number(x.qty) }))
    });
    if (res.code !== undefined && res.code !== 200) {
      ElMessage.error(res.msg || '保存失败');
      return;
    }
    proxy?.$modal.msgSuccess('调拨草稿已保存（库存未变动）');
    createVisible.value = false;
    await getList();
  } finally {
    saving.value = false;
  }
}

async function handlePost(row: any) {
  await proxy?.$modal.confirm(`过账后源仓扣减、目标仓增加且不可撤销，确认对 ${row.transferNo} 过账？`);
  const res: any = await postTransfer(row.id);
  if (res.code !== undefined && res.code !== 200) {
    ElMessage.error(res.msg || '过账失败');
    return;
  }
  proxy?.$modal.msgSuccess('过账成功');
  await getList();
}

async function openDetail(row: any) {
  current.value = row;
  detailVisible.value = true;
  const res: any = await listTransferItems(row.id);
  detailItems.value = res.data || [];
}

function openReverse(row: any) {
  reverseRow.value = row;
  reverseForm.reverseType = 'MISTAKE';
  reverseForm.reason = '';
  reverseVisible.value = true;
}

async function submitReverse() {
  const reason = reverseForm.reason.trim();
  if (reason.length < 2) return;
  await proxy?.$modal.confirm(`红冲不可撤销，确认对 ${reverseRow.value.transferNo} 执行红冲？`);
  reversing.value = true;
  try {
    const res: any = await reverseTransfer(reverseRow.value.id, reason, reverseForm.reverseType);
    if (res.code !== undefined && res.code !== 200) {
      ElMessage.error(res.msg || '红冲失败');
      return;
    }
    proxy?.$modal.msgSuccess('红冲成功，两仓库存已回退');
    reverseVisible.value = false;
    await getList();
  } finally {
    reversing.value = false;
  }
}

function handleExport() {
  exportTransfer(queryParams, `库存调拨明细_${todayStr}.xlsx`);
}

function handlePrint() {
  window.print();
}

onMounted(async () => {
  await loadOptions();
  await getList();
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
.items-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.empty-tip {
  color: #909399;
  font-size: 12px;
  padding: 16px 0;
  text-align: center;
}
.mt12 {
  margin-top: 12px;
}
@media print {
  .title-bar .tip,
  :deep(.el-form),
  :deep(.el-row.mb8),
  :deep(.el-table__fixed-right),
  :deep(.pagination-container) {
    display: none !important;
  }
}
</style>
