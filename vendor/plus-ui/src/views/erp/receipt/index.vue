<template>
  <div class="erp-page app-container">
    <ErpPageHeader title="入库单" />
    <el-form :model="queryParams" :inline="true" v-show="showSearch">
      <el-form-item label="入库单号" prop="receiptNo">
        <el-input v-model="queryParams.receiptNo" placeholder="请输入入库单号" clearable style="width: 190px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="状态" prop="status">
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
        <el-button v-hasPermi="['erp:receipt:add']" type="primary" plain icon="Plus" @click="openCreate">新建入库单</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button v-hasPermi="['erp:receipt:add']" type="success" plain icon="Plus" @click="unorderedVisible = true">无单入库</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button plain icon="Refresh" @click="getList">刷新</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="list" border>
      <el-table-column label="入库单号" prop="receiptNo" min-width="185" show-overflow-tooltip />
      <el-table-column label="采购订单" min-width="180" show-overflow-tooltip>
        <template #default="{ row }">
          <el-tag v-if="!row.orderId" type="info" size="small">无单</el-tag>
          <span v-else>{{ orderNo(row.orderId) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="仓库" min-width="110">
        <template #default="{ row }">{{ warehouseName(row.warehouseId) }}</template>
      </el-table-column>
      <el-table-column label="入库日期" prop="receiptDate" width="110" />
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="docStatusType(row.status)" size="small">{{ docStatusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="过账时间" prop="postTime" width="160" />
      <el-table-column label="操作" width="210" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openDetail(row)">明细</el-button>
          <el-button link type="primary" size="small" @click="openPrint(row)">打印</el-button>
          <el-button link type="primary" size="small" @click="handleExport">导出</el-button>
          <el-button v-if="row.status === '0'" v-hasPermi="['erp:receipt:post']" link type="success" size="small" @click="handlePost(row)">
            过账
          </el-button>
          <el-button v-if="row.status === '1'" v-hasPermi="['erp:receipt:reverse']" link type="danger" size="small" @click="openReverse(row)">
            红冲
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" :total="total" @pagination="getList" />

    <!-- 新建入库单 -->
    <el-dialog v-model="createVisible" title="新建入库单" width="820px" append-to-body :close-on-click-modal="false">
      <el-form :model="form" label-width="90px">
        <el-row :gutter="16">
          <el-col :span="10">
            <el-form-item label="采购订单" required>
              <el-select v-model="form.orderId" placeholder="选择待收货订单" filterable style="width: 100%" @change="onOrderChange">
                <el-option v-for="o in openOrders" :key="o.id" :label="`${o.orderNo}（${statusText(o.status)}）`" :value="o.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="7">
            <el-form-item label="收货仓库">
              <el-input :model-value="warehouseName(currentOrder?.warehouseId)" disabled />
            </el-form-item>
          </el-col>
          <el-col :span="7">
            <el-form-item label="入库日期" required>
              <el-date-picker v-model="form.receiptDate" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-table v-if="form.items.length" :data="form.items" border size="small">
          <el-table-column label="物料" min-width="220">
            <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
          </el-table-column>
          <el-table-column label="待收" width="100" align="right">
            <template #default="{ row }">{{ row.remain }}</template>
          </el-table-column>
          <el-table-column label="本次实收" width="150">
            <template #default="{ row }">
              <el-input-number v-model="row.realQty" :min="0" :max="row.remain" :precision="2" controls-position="right" style="width: 100%" />
            </template>
          </el-table-column>
          <el-table-column label="差异原因" min-width="140">
            <template #default="{ row }">
              <el-input v-model="row.diffReason" placeholder="少收时填写" />
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-else description="先选择一张采购订单" :image-size="60" />
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" :disabled="!form.items.length" @click="submitCreate">保存草稿</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="detailVisible" title="入库明细" size="600px">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="入库单号">{{ current.receiptNo }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ docStatusText(current.status) }}</el-descriptions-item>
        <el-descriptions-item label="采购订单">{{ current.orderId ? orderNo(current.orderId) : '无单' }}</el-descriptions-item>
        <el-descriptions-item label="入库日期">{{ current.receiptDate }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detailItems" border size="small" class="mt12">
        <el-table-column label="物料" min-width="180">
          <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
        </el-table-column>
        <el-table-column label="应收" prop="shouldQty" width="90" align="right" />
        <el-table-column label="实收" prop="realQty" width="90" align="right" />
        <el-table-column label="差异原因" prop="diffReason" min-width="120" show-overflow-tooltip />
      </el-table>
    </el-drawer>

    <!-- 红冲：整单、不可逆，必填原因分类 + 说明 -->
    <el-dialog v-model="reverseVisible" title="红冲入库单" width="480px" append-to-body :close-on-click-modal="false">
      <el-alert type="warning" :closable="false" show-icon title="红冲不可撤销" description="将回退库存与采购订单已收数量，原单置为「已红冲」并留痕。" />
      <el-form :model="reverseForm" label-width="90px" class="mt12">
        <el-form-item label="单据号">
          <span>{{ reverseRow?.receiptNo }}</span>
        </el-form-item>
        <el-form-item label="原因分类" required>
          <el-select v-model="reverseForm.reverseType" style="width: 100%">
            <el-option label="纠正错误" value="MISTAKE" />
            <el-option label="客户退货" value="RETURN" />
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

    <UnorderedDocDialog v-model="unorderedVisible" type="receipt" @success="getList" />
    <DocPrint v-model="printVisible" type="receipt" :record="printRow" />
  </div>
</template>

<script setup name="PurchaseReceipt" lang="ts">
import DocPrint from '@/views/erp/components/DocPrint.vue';
import UnorderedDocDialog from '@/views/erp/components/UnorderedDocDialog.vue';
import { download } from '@/utils/request';
import { addReceipt, listReceipt, listReceiptItems, postReceipt, reverseReceipt } from '@/api/erp/receipt';
import { listPo, listPoItems } from '@/api/erp/po';
import { listWarehouse } from '@/api/erp/warehouse';
import { listItem } from '@/api/erp/item';

const { proxy } = getCurrentInstance() as any;

const unorderedVisible = ref(false);
const printVisible = ref(false);
const printRow = ref<any>(null);

const STATUS: Record<string, string> = { '0': '草稿', '1': '已审核', '2': '部分入库', '3': '全部入库', '4': '已关闭' };
const statusText = (s: string) => STATUS[s] || s;

/** 单据自身状态：0 草稿 / 1 已过账 / 2 已红冲（与采购订单状态分开） */
const DOC_STATUS: Record<string, string> = { '0': '草稿', '1': '已过账', '2': '已红冲' };
const docStatusText = (s: string) => DOC_STATUS[s] || s;
const docStatusType = (s: string) => (s === '1' ? 'success' : s === '2' ? 'danger' : 'info');

const loading = ref(false);
const saving = ref(false);
const showSearch = ref(true);
const list = ref<any[]>([]);
const total = ref(0);
const warehouses = ref<any[]>([]);
const orders = ref<Record<string, string>>({});
const openOrders = ref<any[]>([]);
const itemCache = ref<Record<string, string>>({});

const queryParams = reactive<any>({ pageNum: 1, pageSize: 10, receiptNo: undefined, status: undefined });

const createVisible = ref(false);
const form = reactive<any>({ orderId: undefined, receiptDate: undefined, remark: undefined, items: [] });
const currentOrder = ref<any>(null);

const detailVisible = ref(false);
const detailItems = ref<any[]>([]);
const current = ref<any>({});

const reverseVisible = ref(false);
const reversing = ref(false);
const reverseRow = ref<any>(null);
const reverseForm = reactive<{ reverseType: 'MISTAKE' | 'RETURN'; reason: string }>({ reverseType: 'MISTAKE', reason: '' });

const orderNo = (id: any) => orders.value[id] || id;
const warehouseName = (id: any) => warehouses.value.find((w) => w.id === id)?.warehouseName || id;
const itemLabel = (id: any) => itemCache.value[id] || id;

/** 按当前筛选条件导出明细 Excel */
const handleExport = () => {
  download(
    '/erp/receipt/export',
    { receiptNo: queryParams.receiptNo ?? undefined, status: queryParams.status ?? undefined },
    `采购入库明细_${Date.now()}.xlsx`
  );
};

const openPrint = (row: any) => {
  printRow.value = row;
  printVisible.value = true;
};

async function getList() {
  loading.value = true;
  try {
    const res: any = await listReceipt(queryParams);
    list.value = res.data.rows;
    total.value = res.data.total;
    await ensureOrders();
  } finally {
    loading.value = false;
  }
}

/** 订单号 + 物料名缓存（列表只存 id） */
async function ensureOrders() {
  const [po, items] = await Promise.all([
    listPo({ pageNum: 1, pageSize: 200 }),
    listItem({ pageNum: 1, pageSize: 200 })
  ]);
  (po as any).data.rows.forEach((o: any) => (orders.value[o.id] = o.orderNo));
  (items as any).data.rows.forEach((it: any) => (itemCache.value[it.id] = `${it.itemCode} ${it.itemName}`));
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function resetQuery() {
  queryParams.receiptNo = undefined;
  queryParams.status = undefined;
  handleQuery();
}

async function openCreate() {
  const res: any = await listPo({ pageNum: 1, pageSize: 200 });
  openOrders.value = res.data.rows.filter((o: any) => ['1', '2'].includes(o.status));
  res.data.rows.forEach((o: any) => (orders.value[o.id] = o.orderNo));
  if (!openOrders.value.length) {
    proxy?.$modal.msgWarning('没有待收货的采购订单');
    return;
  }
  form.orderId = undefined;
  form.remark = undefined;
  form.receiptDate = new Date().toISOString().slice(0, 10);
  form.items = [];
  currentOrder.value = null;
  createVisible.value = true;
}

async function onOrderChange(orderId: any) {
  currentOrder.value = openOrders.value.find((o: any) => o.id === orderId) || null;
  const res: any = await listPoItems(orderId);
  form.items = res.data
    .map((it: any) => ({ ...it, remain: Number(it.qty) - Number(it.receivedQty || 0) }))
    .filter((it: any) => it.remain > 0)
    .map((it: any) => ({ orderItemId: it.id, itemId: it.itemId, remain: it.remain, realQty: it.remain, diffReason: undefined }));
}

async function submitCreate() {
  const items = form.items.filter((i: any) => i.realQty > 0);
  if (!items.length) {
    proxy?.$modal.msgWarning('实收数量不能全为 0');
    return;
  }
  saving.value = true;
  try {
    await addReceipt({
      orderId: form.orderId,
      warehouseId: currentOrder.value.warehouseId,
      receiptDate: form.receiptDate,
      remark: form.remark,
      items: items.map((i: any) => ({ orderItemId: i.orderItemId, realQty: i.realQty, diffReason: i.diffReason }))
    });
    proxy?.$modal.msgSuccess('入库单已创建，请过账');
    createVisible.value = false;
    getList();
  } finally {
    saving.value = false;
  }
}

async function openDetail(row: any) {
  current.value = row;
  const res: any = await listReceiptItems(row.id);
  detailItems.value = res.data;
  detailVisible.value = true;
}

async function handlePost(row: any) {
  await proxy?.$modal.confirm(`过账将增加库存并回写采购订单，确认对 ${row.receiptNo} 过账？`);
  await postReceipt(row.id);
  proxy?.$modal.msgSuccess('过账成功');
  getList();
}

/** 红冲入口：弹窗填写原因 → 二次确认 → 调后端 → 刷新列表 */
function openReverse(row: any) {
  reverseRow.value = row;
  reverseForm.reverseType = 'MISTAKE';
  reverseForm.reason = '';
  reverseVisible.value = true;
}

async function submitReverse() {
  const reason = reverseForm.reason.trim();
  if (reason.length < 2) {
    proxy?.$modal.msgWarning('红冲原因至少 2 个字');
    return;
  }
  await proxy?.$modal.confirm(`红冲不可撤销，确认对 ${reverseRow.value.receiptNo} 执行红冲？`);
  reversing.value = true;
  try {
    await reverseReceipt(reverseRow.value.id, reason, reverseForm.reverseType);
    proxy?.$modal.msgSuccess('已红冲，库存与订单数量已回退');
    reverseVisible.value = false;
    getList();
  } finally {
    reversing.value = false;
  }
}

onMounted(async () => {
  const w: any = await listWarehouse({ pageNum: 1, pageSize: 100 });
  warehouses.value = w.data.rows;
  await ensureOrders();
  getList();
});

defineExpose({ getList });
</script>

<style scoped>
.mt12 {
  margin-top: 12px;
}
</style>
