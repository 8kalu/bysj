<template>
  <div>
  <el-dialog v-model="visible" :title="isReceipt ? '无单入库' : '无单出库'" width="760px" append-to-body :close-on-click-modal="false">
    <el-alert type="info" :closable="false" show-icon class="mb-2">
      {{ isReceipt ? '临时补货 / 样品 / 报损回补' : '样品 / 客户补发 / 报损' }}：不关联订单、不参与按订单维度统计，往来单位请写在备注里。
      无单出库不预占、不释放锁定，过账时按实时可用量校验。
    </el-alert>
    <el-form :model="form" label-width="90px">
      <el-row :gutter="16">
        <el-col :span="12">
          <el-form-item :label="isReceipt ? '收货仓库' : '发货仓库'" required>
            <el-select v-model="form.warehouseId" filterable placeholder="选择仓库" style="width: 100%">
              <el-option v-for="w in warehouses" :key="w.id" :label="w.warehouseName" :value="w.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item :label="isReceipt ? '入库日期' : '出库日期'" required>
            <el-date-picker v-model="form.bizDate" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
        </el-col>
      </el-row>
      <el-form-item label="用途备注">
        <el-input v-model="form.remark" placeholder="例如：样品入库 / 客户补发；往来单位写这里" />
      </el-form-item>
      <div class="items-bar">
        <el-button plain icon="Plus" @click="addLine">添加明细</el-button>
        <el-button plain @click="openPaste">批量粘贴</el-button>
        <span class="qty-hint">合计数量：{{ totalQty }}</span>
      </div>
      <el-table :data="form.items" border size="small">
        <el-table-column label="物料" min-width="260">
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
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submit">保存草稿</el-button>
    </template>
  </el-dialog>

  <!-- 明细批量粘贴：复用调拨的两列解析，不做 Excel 文件导入 -->
  <el-dialog v-model="pasteVisible" title="批量粘贴明细" width="640px" append-to-body>
    <el-alert type="info" :closable="false" show-icon class="mb-2">
      每行：<b>物料编码 / 数量</b>。支持 Tab 或逗号分隔，首行表头自动跳过；出现错误行时整批不导入。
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
  </div>
</template>

<script setup name="UnorderedDocDialog" lang="ts">
import { computed, getCurrentInstance, reactive, ref, watch } from 'vue';
import { ElMessage } from 'element-plus';
import { addUnorderedReceipt } from '@/api/erp/receipt';
import { addUnorderedShipment } from '@/api/erp/shipment';
import { listItem } from '@/api/erp/item';
import { listWarehouse } from '@/api/erp/warehouse';
import { parseTransferPaste } from '@/utils/erpPaste';

const props = defineProps<{ modelValue: boolean; type: 'receipt' | 'shipment' }>();
const emit = defineEmits(['update:modelValue', 'success']);
const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v)
});
const isReceipt = computed(() => props.type === 'receipt');
const { proxy } = getCurrentInstance() as any;

const today = new Date();
const todayStr = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;

const warehouses = ref<any[]>([]);
const itemOptions = ref<any[]>([]);
const saving = ref(false);
const form = reactive<any>({ warehouseId: undefined, bizDate: todayStr, remark: '', items: [] });
const totalQty = computed(() => form.items.reduce((s: number, r: any) => s + Number(r.qty || 0), 0));

const pasteVisible = ref(false);
const pasteText = ref('');
const pasteErrors = ref<string[]>([]);

function reset() {
  form.warehouseId = undefined;
  form.bizDate = todayStr;
  form.remark = '';
  form.items = [];
  pasteText.value = '';
  pasteErrors.value = [];
}

async function loadOptions() {
  const [w, i]: any = await Promise.all([
    listWarehouse({ pageNum: 1, pageSize: 200 }),
    listItem({ pageNum: 1, pageSize: 500 })
  ]);
  warehouses.value = w.data?.rows || [];
  itemOptions.value = i.data?.rows || [];
}

watch(
  () => props.modelValue,
  (v) => {
    if (v) {
      reset();
      void loadOptions();
    }
  }
);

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
  form.items = form.items.filter((x: any) => x.itemId !== undefined);
  pasteVisible.value = false;
  proxy?.$modal.msgSuccess(`已追加 ${result.rows.length} 行明细`);
}

async function submit() {
  if (!form.warehouseId) {
    ElMessage.warning('请选择仓库');
    return;
  }
  if (!form.bizDate) {
    ElMessage.warning('请选择单据日期');
    return;
  }
  const items = form.items.filter((x: any) => x.itemId !== undefined && Number(x.qty) > 0);
  if (!items.length) {
    ElMessage.warning('请至少填写一条有效明细（物料 + 数量 > 0）');
    return;
  }
  const payload: any = {
    warehouseId: form.warehouseId,
    [isReceipt.value ? 'receiptDate' : 'shipmentDate']: form.bizDate,
    remark: form.remark,
    items: items.map((x: any) => ({ itemId: x.itemId, qty: Number(x.qty) }))
  };
  saving.value = true;
  try {
    const res: any = isReceipt.value ? await addUnorderedReceipt(payload) : await addUnorderedShipment(payload);
    if (res?.code !== undefined && res.code !== 200) {
      ElMessage.error(res.msg || '保存失败');
      return;
    }
    proxy?.$modal.msgSuccess('无单单据已创建，请在列表中过账');
    visible.value = false;
    emit('success');
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.items-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.qty-hint {
  font-size: 12px;
  color: #909399;
}
.empty-tip {
  padding: 12px 0;
  font-size: 12px;
  color: #909399;
  text-align: center;
}
.mb-2 {
  margin-bottom: 8px;
}
.mt-2 {
  margin-top: 8px;
}
</style>
