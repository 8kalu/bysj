<template>
  <el-dialog v-model="visible" :title="docTitle" width="900px" top="4vh" append-to-body destroy-on-close class="doc-print-dialog">
    <div class="doc-toolbar">
      <el-button type="primary" icon="Printer" @click="doPrint">打印</el-button>
      <span class="doc-tip">打印时会自动隐藏系统界面，只输出单据</span>
    </div>

    <div ref="sheetRef" class="print-sheet">
      <div class="sheet-head">
        <div class="company">{{ companyName }}</div>
        <div class="doc-title">{{ docTitle }}</div>
      </div>

      <div class="meta-grid">
        <div class="meta-item"><span class="meta-label">单号</span>{{ head.no }}</div>
        <div class="meta-item"><span class="meta-label">日期</span>{{ head.date }}</div>
        <div class="meta-item"><span class="meta-label">{{ partnerLabel }}</span>{{ head.partner }}</div>
        <div class="meta-item"><span class="meta-label">仓库</span>{{ head.warehouse }}</div>
        <div class="meta-item"><span class="meta-label">状态</span>{{ head.status }}</div>
        <div class="meta-item"><span class="meta-label">关联单号</span>{{ head.refNo || '-' }}</div>
      </div>

      <div class="meta-grid wide">
        <div class="meta-item"><span class="meta-label">地址</span>{{ head.partnerAddress || '-' }}</div>
        <div class="meta-item"><span class="meta-label">税号</span>{{ head.partnerTax || '-' }}</div>
        <div class="meta-item"><span class="meta-label">联系人</span>{{ head.partnerContact || '-' }}</div>
      </div>

      <table class="line-table">
        <thead>
          <tr>
            <th style="width: 44px">序号</th>
            <th style="width: 110px">物料编码</th>
            <th>物料名称</th>
            <th style="width: 80px">规格</th>
            <th style="width: 56px">单位</th>
            <th style="width: 78px">数量</th>
            <th v-if="withPrice" style="width: 88px">单价</th>
            <th v-if="withPrice" style="width: 96px">金额</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(l, i) in lines" :key="i">
            <td class="c">{{ i + 1 }}</td>
            <td>{{ l.itemCode }}</td>
            <td>{{ l.itemName }}</td>
            <td>{{ l.spec || '-' }}</td>
            <td class="c">{{ l.unit || '-' }}</td>
            <td class="r">{{ num(l.qty) }}</td>
            <td v-if="withPrice" class="r">{{ num(l.price) }}</td>
            <td v-if="withPrice" class="r">{{ money(l.amount) }}</td>
          </tr>
          <tr v-if="!lines.length">
            <td :colspan="withPrice ? 8 : 6" class="c empty">无明细</td>
          </tr>
        </tbody>
        <tfoot v-if="withPrice">
          <tr>
            <td :colspan="5" class="r">合计</td>
            <td class="r">{{ num(totalQty) }}</td>
            <td></td>
            <td class="r strong">{{ money(totalAmount) }}</td>
          </tr>
        </tfoot>
        <tfoot v-else>
          <tr>
            <td :colspan="5" class="r">合计</td>
            <td class="r">{{ num(totalQty) }}</td>
          </tr>
        </tfoot>
      </table>

      <div v-if="head.remark" class="remark">备注：{{ head.remark }}</div>

      <div class="sign-row">
        <div class="sign-item">制单：______________</div>
        <div class="sign-item">审核：______________</div>
        <div class="sign-item">{{ signLabel }}：______________</div>
      </div>

      <div class="sheet-foot">打印时间：{{ printTime }}</div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { listPo, listPoItems } from '@/api/erp/po';
import { listSo, listSoItems } from '@/api/erp/so';
import { listReceiptItems } from '@/api/erp/receipt';
import { listShipmentItems } from '@/api/erp/shipment';
import { listSupplier } from '@/api/erp/supplier';
import { listCustomer } from '@/api/erp/customer';
import { listWarehouse } from '@/api/erp/warehouse';
import { listItem } from '@/api/erp/item';

const props = defineProps<{
  modelValue: boolean;
  type: 'po' | 'so' | 'receipt' | 'shipment';
  record?: any;
}>();

const emit = defineEmits(['update:modelValue']);

const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v)
});

const companyName = '跨境电子商务有限公司';
const sheetRef = ref<HTMLElement>();
const lines = ref<any[]>([]);
const head = reactive<any>({
  no: '',
  date: '',
  partner: '',
  warehouse: '',
  status: '',
  refNo: '',
  remark: '',
  partnerAddress: '',
  partnerTax: '',
  partnerContact: ''
});

const DOC_CONF: Record<string, { title: string; partner: string; sign: string; withPrice: boolean }> = {
  po: { title: '采购订单', partner: '供应商', sign: '收货', withPrice: true },
  so: { title: '销售订单', partner: '客户', sign: '发货', withPrice: true },
  receipt: { title: '采购入库单', partner: '供应商', sign: '仓管', withPrice: false },
  shipment: { title: '销售出库单', partner: '客户', sign: '仓管', withPrice: false }
};

const conf = computed(() => DOC_CONF[props.type]);
const docTitle = computed(() => conf.value.title);
const partnerLabel = computed(() => conf.value.partner);
const signLabel = computed(() => conf.value.sign);
const withPrice = computed(() => conf.value.withPrice);

const PO_STATUS: Record<string, string> = { '0': '草稿', '1': '已审核', '2': '部分入库', '3': '全部入库', '4': '已关闭' };
const SO_STATUS: Record<string, string> = { '0': '草稿', '1': '已审核', '2': '部分发货', '3': '全部发货', '4': '已关闭' };
const R_STATUS: Record<string, string> = { '0': '草稿', '1': '已过账', '2': '已红冲' };

const num = (v: any) => (v == null ? '-' : Number(v).toFixed(2));
const money = (v: any) => (v == null ? '-' : Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const printTime = computed(() => new Date().toLocaleString('zh-CN'));

const totalQty = computed(() => lines.value.reduce((s, l) => s + Number(l.qty || 0), 0));
const totalAmount = computed(() => lines.value.reduce((s, l) => s + Number(l.amount || 0), 0));

/** 物料/仓库/往来单位名称缓存，一次拉齐避免多次请求 */
const names = ref<{ items: Record<string, any>; warehouses: Record<string, string>; partners: Record<string, string>; partnerInfo: Record<string, any>; orders: Record<string, string> }>({
  items: {},
  warehouses: {},
  partners: {},
  partnerInfo: {},
  orders: {}
});

async function loadNames() {
  const [items, warehouses] = await Promise.all([
    listItem({ pageNum: 1, pageSize: 300 }),
    listWarehouse({ pageNum: 1, pageSize: 100 })
  ]);
  (items as any).data.rows.forEach((it: any) => {
    names.value.items[it.id] = it;
  });
  (warehouses as any).data.rows.forEach((w: any) => {
    names.value.warehouses[w.id] = w.warehouseName;
  });
}

async function loadPartner() {
  if (props.type === 'po' || props.type === 'receipt') {
    const res: any = await listSupplier({ pageNum: 1, pageSize: 300 });
    res.data.rows.forEach((s: any) => {
      names.value.partners[s.id] = s.supplierName;
      names.value.partnerInfo[s.id] = s;
    });
  } else {
    const res: any = await listCustomer({ pageNum: 1, pageSize: 300 });
    res.data.rows.forEach((c: any) => {
      names.value.partners[c.id] = c.customerName;
      names.value.partnerInfo[c.id] = c;
    });
  }
}

/** 入库/出库单只存 orderId，需要反查订单号与往来单位 */
async function loadRefOrders() {
  const [po, so] = await Promise.all([listPo({ pageNum: 1, pageSize: 300 }), listSo({ pageNum: 1, pageSize: 300 })]);
  (po as any).data.rows.forEach((o: any) => {
    names.value.orders[o.id] = o.orderNo;
    names.value.orders[`po-${o.id}`] = o.supplierId;
  });
  (so as any).data.rows.forEach((o: any) => {
    names.value.orders[o.id] = o.orderNo;
    names.value.orders[`so-${o.id}`] = o.customerId;
  });
}

async function build() {
  const r = props.record || {};
  lines.value = [];
  Object.assign(head, {
    no: '',
    date: '',
    partner: '',
    warehouse: '',
    status: '',
    refNo: '',
    remark: r.remark || '',
    partnerAddress: '',
    partnerTax: '',
    partnerContact: ''
  });

  await loadNames();

  if (props.type === 'po') {
    const res: any = await listPoItems(r.id);
    const supplierId = r.supplierId;
    head.no = r.orderNo;
    head.date = r.orderDate;
    head.refNo = '';
    head.status = PO_STATUS[r.status] || r.status;
    head.warehouse = names.value.warehouses[r.warehouseId] || '-';
    if (!names.value.partners[supplierId]) await loadPartner();
    head.partner = names.value.partners[supplierId] || '-';
    lines.value = res.data.map((it: any) => toLine(it, it.qty, it.price, it.amount ?? Number(it.qty) * Number(it.price)));
  } else if (props.type === 'so') {
    const res: any = await listSoItems(r.id);
    head.no = r.orderNo;
    head.date = r.orderDate;
    head.status = SO_STATUS[r.status] || r.status;
    head.warehouse = names.value.warehouses[r.warehouseId] || '-';
    if (!names.value.partners[r.customerId]) await loadPartner();
    head.partner = names.value.partners[r.customerId] || '-';
    lines.value = res.data.map((it: any) => toLine(it, it.qty, it.price, Number(it.qty) * Number(it.price)));
  } else if (props.type === 'receipt') {
    const res: any = await listReceiptItems(r.id);
    await loadRefOrders();
    await loadPartner();
    head.no = r.receiptNo;
    head.date = r.receiptDate;
    head.refNo = r.orderId ? (names.value.orders[r.orderId] || r.orderId) : '无单';
    head.status = R_STATUS[r.status] || r.status;
    head.warehouse = names.value.warehouses[r.warehouseId] || '-';
    head.partner = names.value.partners[names.value.orders[`po-${r.orderId}`]] || '-';
    lines.value = res.data.map((it: any) => toLine(it, it.realQty));
  } else {
    const res: any = await listShipmentItems(r.id);
    await loadRefOrders();
    await loadPartner();
    head.no = r.shipmentNo;
    head.date = r.shipmentDate;
    head.refNo = r.orderId ? (names.value.orders[r.orderId] || r.orderId) : '无单';
    head.status = R_STATUS[r.status] || r.status;
    head.warehouse = names.value.warehouses[r.warehouseId] || '-';
    head.partner = names.value.partners[names.value.orders[`so-${r.orderId}`]] || '-';
    lines.value = res.data.map((it: any) => toLine(it, it.realQty));
  }

  // 统一补充往来单位联系信息（地址/税号/联系人，打印对外单据要用）
  const pid =
    props.type === 'po'
      ? r.supplierId
      : props.type === 'so'
        ? r.customerId
        : props.type === 'receipt'
          ? names.value.orders[`po-${r.orderId}`]
          : names.value.orders[`so-${r.orderId}`];
  const info = names.value.partnerInfo[pid as any] || {};
  head.partnerAddress = info.address || '-';
  head.partnerTax = info.taxNo || '-';
  head.partnerContact = [info.contact, info.phone].filter(Boolean).join(' / ') || '-';
}

function toLine(item: any, qty: any, price?: any, amount?: any) {
  const meta = names.value.items[item.itemId] || {};
  return {
    itemCode: meta.itemCode || item.itemId,
    itemName: meta.itemName || '-',
    spec: meta.spec,
    unit: meta.unit,
    qty,
    price,
    amount
  };
}

watch(
  () => props.modelValue,
  async (open) => {
    if (open) await build();
  }
);

function doPrint() {
  window.print();
}
</script>

<style scoped>
.doc-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.doc-tip {
  font-size: 12px;
  color: #909399;
}
.print-sheet {
  padding: 28px 32px;
  background: #fff;
  color: #000;
  font-size: 12px;
  border: 1px solid var(--el-border-color-lighter);
}
.sheet-head {
  text-align: center;
  margin-bottom: 18px;
}
.company {
  font-size: 15px;
  letter-spacing: 2px;
  margin-bottom: 8px;
}
.doc-title {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 6px;
}
.meta-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px 16px;
  margin-bottom: 14px;
}
.meta-grid.wide {
  grid-template-columns: 2fr 1fr 1fr;
  padding-bottom: 10px;
  border-bottom: 1px dashed #999;
}
.meta-label {
  color: #666;
  display: inline-block;
  width: 62px;
}
.line-table {
  width: 100%;
  border-collapse: collapse;
}
.line-table th,
.line-table td {
  border: 1px solid #000;
  padding: 5px 6px;
}
.line-table th {
  background: #f2f2f2;
  font-weight: 600;
}
.c {
  text-align: center;
}
.r {
  text-align: right;
}
.strong {
  font-weight: 700;
}
.empty {
  color: #999;
}
.remark {
  margin-top: 10px;
}
.sign-row {
  display: flex;
  justify-content: space-between;
  margin-top: 36px;
}
.sign-item {
  font-size: 12px;
}
.sheet-foot {
  margin-top: 18px;
  font-size: 11px;
  color: #999;
  text-align: right;
}
</style>

<style>
@media print {
  /* 只让单据可见；祖先元素用 visibility 藏，不能 display:none，否则单据一起没了 */
  body * {
    visibility: hidden !important;
  }
  .print-sheet,
  .print-sheet * {
    visibility: visible !important;
  }
  .print-sheet {
    position: absolute !important;
    left: 0 !important;
    top: 0 !important;
    width: 100% !important;
    border: none !important;
  }
  /* 弹窗容器在打印时必须还原成普通流，否则会被裁剪 */
  .el-overlay,
  .el-overlay-dialog,
  .el-dialog {
    position: static !important;
    height: auto !important;
    max-height: none !important;
    overflow: visible !important;
    margin: 0 !important;
    padding: 0 !important;
    background: transparent !important;
    box-shadow: none !important;
  }
  .doc-toolbar,
  .el-dialog__header,
  .el-dialog__footer {
    display: none !important;
  }
}
</style>
