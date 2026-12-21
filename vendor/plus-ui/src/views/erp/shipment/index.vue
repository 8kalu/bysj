<template>
  <div class="erp-page app-container">
    <ErpPageHeader title="出库单" />
    <el-form :model="queryParams" :inline="true" v-show="showSearch">
      <el-form-item label="出库单号" prop="shipmentNo">
        <el-input v-model="queryParams.shipmentNo" placeholder="请输入出库单号" clearable style="width: 190px" @keyup.enter="handleQuery" />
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
        <el-button v-hasPermi="['erp:shipment:add']" type="primary" plain icon="Plus" @click="unorderedVisible = true">无单出库</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button plain icon="Refresh" @click="getList">刷新</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="list" border>
      <el-table-column label="出库单号" prop="shipmentNo" min-width="185" show-overflow-tooltip />
      <el-table-column label="订单号" min-width="180" show-overflow-tooltip>
        <template #default="{ row }">
          <el-tag v-if="!row.orderId" type="info" size="small">无单</el-tag>
          <span v-else>{{ orderNo(row.orderId) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="仓库" min-width="110">
        <template #default="{ row }">{{ warehouseName(row.warehouseId) }}</template>
      </el-table-column>
      <el-table-column label="出库日期" prop="shipmentDate" width="110" />
      <el-table-column label="物流渠道" prop="logisticsChannel" width="110" />
      <el-table-column label="运单号" prop="trackingNo" min-width="150" show-overflow-tooltip />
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
          <el-button
            v-if="row.status === '0'"
            v-hasPermi="['erp:shipment:post']"
            link
            type="success"
            size="small"
            @click="handlePost(row)"
          >
            过账
          </el-button>
          <el-button v-if="row.status === '1'" v-hasPermi="['erp:shipment:reverse']" link type="danger" size="small" @click="openReverse(row)">
            红冲
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" :total="total" @pagination="getList" />

    <el-drawer v-model="detailVisible" title="出库明细" size="600px">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="出库单号">{{ current.shipmentNo }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ docStatusText(current.status) }}</el-descriptions-item>
        <el-descriptions-item label="订单号">{{ current.orderId ? orderNo(current.orderId) : '无单' }}</el-descriptions-item>
        <el-descriptions-item label="出库日期">{{ current.shipmentDate }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detailItems" border size="small" class="mt12">
        <el-table-column label="物料" min-width="180">
          <template #default="{ row }">{{ itemLabel(row.itemId) }}</template>
        </el-table-column>
        <el-table-column label="应发" prop="shouldQty" width="90" align="right" />
        <el-table-column label="实发" prop="realQty" width="90" align="right" />
        <el-table-column label="差异原因" prop="diffReason" min-width="120" show-overflow-tooltip />
      </el-table>
    </el-drawer>

    <!-- 红冲：整单、不可逆，必填原因分类 + 说明 -->
    <el-dialog v-model="reverseVisible" title="红冲出库单" width="480px" append-to-body :close-on-click-modal="false">
      <el-alert type="warning" :closable="false" show-icon title="红冲不可撤销" description="将回退库存与销售订单已发数量，原单置为「已红冲」并留痕。" />
      <el-form :model="reverseForm" label-width="90px" class="mt12">
        <el-form-item label="单据号">
          <span>{{ reverseRow?.shipmentNo }}</span>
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

    <UnorderedDocDialog v-model="unorderedVisible" type="shipment" @success="getList" />
    <DocPrint v-model="printVisible" type="shipment" :record="printRow" />
  </div>
</template>

<script setup name="SalesShipment" lang="ts">
import DocPrint from '@/views/erp/components/DocPrint.vue';
import UnorderedDocDialog from '@/views/erp/components/UnorderedDocDialog.vue';
import { download } from '@/utils/request';
import { listShipment, listShipmentItems, postShipment, reverseShipment } from '@/api/erp/shipment';
import { listSo } from '@/api/erp/so';
import { listWarehouse } from '@/api/erp/warehouse';
import { listItem } from '@/api/erp/item';

const { proxy } = getCurrentInstance() as any;

const unorderedVisible = ref(false);
const printVisible = ref(false);
const printRow = ref<any>(null);

/** 单据自身状态：0 草稿 / 1 已过账 / 2 已红冲 */
const DOC_STATUS: Record<string, string> = { '0': '草稿', '1': '已过账', '2': '已红冲' };
const docStatusText = (s: string) => DOC_STATUS[s] || s;
const docStatusType = (s: string) => (s === '1' ? 'success' : s === '2' ? 'danger' : 'info');

const loading = ref(false);
const showSearch = ref(true);
const list = ref<any[]>([]);
const total = ref(0);
const warehouses = ref<any[]>([]);
const orders = ref<Record<string, string>>({});
const itemCache = ref<Record<string, string>>({});

const queryParams = reactive<any>({ pageNum: 1, pageSize: 10, shipmentNo: undefined, status: undefined });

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
    '/erp/shipment/export',
    { shipmentNo: queryParams.shipmentNo ?? undefined, status: queryParams.status ?? undefined },
    `销售出库明细_${Date.now()}.xlsx`
  );
};

const openPrint = (row: any) => {
  printRow.value = row;
  printVisible.value = true;
};

async function getList() {
  loading.value = true;
  try {
    const res: any = await listShipment(queryParams);
    list.value = res.data.rows;
    total.value = res.data.total;
    await ensureOrders(res.data.rows.map((r: any) => r.orderId));
  } finally {
    loading.value = false;
  }
}

/** 订单号缓存：出库单只存 orderId，展示时补一次 */
async function ensureOrders(ids: number[]) {
  const missing = [...new Set(ids)].filter((id) => !orders.value[id]);
  if (!missing.length) return;
  const res: any = await listSo({ pageNum: 1, pageSize: 200 });
  res.data.rows.forEach((o: any) => {
    orders.value[o.id] = o.orderNo;
    if (o.customerId) orders.value[`c${o.id}`] = o.customerId;
  });
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function resetQuery() {
  queryParams.shipmentNo = undefined;
  queryParams.status = undefined;
  handleQuery();
}

async function openDetail(row: any) {
  current.value = row;
  const res: any = await listShipmentItems(row.id);
  detailItems.value = res.data;
  const ids = [...new Set(res.data.map((i: any) => i.itemId))].filter((id: any) => !itemCache.value[id]);
  if (ids.length) {
    const items: any = await listItem({ pageNum: 1, pageSize: 200 });
    items.data.rows.forEach((it: any) => (itemCache.value[it.id] = `${it.itemCode} ${it.itemName}`));
  }
  detailVisible.value = true;
}

async function handlePost(row: any) {
  await proxy?.$modal.confirm(`过账将扣减库存并释放预留，确认对 ${row.shipmentNo} 过账？`);
  await postShipment(row.id);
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
  await proxy?.$modal.confirm(`红冲不可撤销，确认对 ${reverseRow.value.shipmentNo} 执行红冲？`);
  reversing.value = true;
  try {
    await reverseShipment(reverseRow.value.id, reason, reverseForm.reverseType);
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
  getList();
});

defineExpose({ getList });
</script>

<style scoped>
.mt12 {
  margin-top: 12px;
}
</style>
