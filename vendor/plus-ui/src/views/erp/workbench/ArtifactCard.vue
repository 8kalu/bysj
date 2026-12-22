<template>
  <article class="artifact" :class="{ 'is-draft': block.type === 'draft' }">
    <button class="artifact__title" type="button" :aria-expanded="artifact.open" @click="$emit('toggle')">
      <el-icon><component :is="icon" /></el-icon>
      <span>{{ title }}</span>
      <el-icon class="artifact__chevron"><ArrowDown v-if="artifact.open" /><ArrowRight v-else /></el-icon>
    </button>

    <div v-if="artifact.open" class="artifact__body">
      <template v-if="block.type === 'citation_list' || block.type === 'candidate_list'">
        <p v-if="block.type === 'candidate_list'" class="artifact__muted">仅供核对，与当前答复的引用分开。</p>
        <button v-for="entry in block.items" :key="entry.chunkId" class="source" type="button" @click="$emit('citation', entry.chunkId)">
          <span class="source__title">{{ entry.title || entry.clauseNo }} <el-icon><ArrowRight /></el-icon></span>
          <span class="artifact__muted">{{ entry.docTitle }} · {{ entry.clauseNo }}</span>
          <span class="source__excerpt">{{ entry.snippet }}</span>
        </button>
      </template>
      <template v-else-if="block.type === 'citation'">
        <p class="artifact__muted">{{ block.docTitle }} · {{ block.clauseNo }}</p>
        <p>{{ block.text }}</p>
        <el-button text type="primary" @click="$emit('citation', block.chunkId)">核对原文</el-button>
      </template>
      <el-table v-else-if="block.type === 'table'" :data="block.rows" size="small" max-height="260" class="artifact__table">
        <el-table-column v-for="column in block.columns" :key="column" :prop="column" :label="columnName(column)"
          :min-width="column === 'orderNo' ? 145 : 80" show-overflow-tooltip />
      </el-table>
      <dl v-else-if="block.type === 'kpi'" class="metrics">
        <div v-for="item in block.items" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.value ?? '—' }}</dd></div>
      </dl>
      <p v-else-if="block.type === 'text'" class="artifact__text">{{ block.text }}</p>
      <template v-else-if="block.type === 'draft'">
        <div class="draft-summary">
          <span>{{ block.summary.supplierName }}</span>
          <strong>{{ money(block.summary.totalAmount, block.summary.currency) }}</strong>
          <span class="artifact__muted">{{ block.items.length }} 项物料 · 折合 {{ money(artifact.confirmation?.amountBase ?? block.summary.amountBase) }}</span>
        </div>
        <div v-if="artifact.confirmation" class="draft-actions">
          <el-tag type="success" effect="plain">已建单</el-tag>
          <el-button type="primary" link @click="$emit('order', artifact.confirmation.orderNo)">{{ artifact.confirmation.orderNo }}</el-button>
        </div>
        <el-button v-else type="primary" size="small" @click="$emit('draft')">核对并确认</el-button>
      </template>
    </div>
  </article>
</template>

<script setup lang="ts">
import { ArrowDown, ArrowRight, DataAnalysis, Document, Files, ShoppingCart, Tickets } from '@element-plus/icons-vue';
import { money } from './types';
import type { Artifact, ErpId } from './types';

const props = defineProps<{ artifact: Artifact }>();
defineEmits<{ toggle: []; citation: [id: ErpId]; draft: []; order: [orderNo: string] }>();

const block = computed(() => props.artifact.block);
const icon = computed(() => ({
  citation: Document, citation_list: Document, candidate_list: Files, draft: ShoppingCart,
  table: Tickets, kpi: DataAnalysis, text: Document
})[block.value.type]);
const title = computed(() => {
  if (block.value.type === 'draft' && props.artifact.confirmation) return '采购草稿已确认';
  if (block.value.type === 'citation_list' || block.value.type === 'candidate_list') {
    return `${block.value.title} · ${block.value.items.length}`;
  }
  return block.value.title;
});

const columns: Record<string, string> = {
  orderNo: '单号', supplierId: '供应商', statusLabel: '状态', status: '状态', totalQty: '数量',
  totalAmount: '原币金额', expectDate: '期望到货', orderDate: '下单日期', lineNo: '行号', itemId: '物料',
  itemCode: '物料编码', itemName: '物料名称', qty: '账面', receivedQty: '已入库', price: '单价',
  amount: '金额', warehouseId: '仓库', batchNo: '批次', lockedQty: '已锁定', available: '可用', currency: '币种'
};
const columnName = (value: string) => columns[value] ?? value;
</script>

<style scoped>
.artifact { min-width: 0; border: 1px solid var(--app-surface-border); border-radius: 10px; background: var(--app-surface-bg); }
.artifact.is-draft { border-color: var(--el-color-primary-light-5); }
.artifact__title {
  display: flex; align-items: center; gap: 7px; width: 100%; padding: 10px 11px; border: 0;
  background: transparent; color: var(--app-text-title); font-weight: 650; text-align: left; cursor: pointer;
}
.artifact__title > span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.artifact__title > .el-icon:first-child { color: var(--el-color-primary); }
.artifact__chevron, .artifact__muted { color: var(--app-text-muted); }
.artifact__body { display: grid; gap: 9px; min-width: 0; padding: 0 11px 11px; font-size: 13px; }
.artifact__body p { margin: 0; line-height: 1.6; }
.artifact__muted { font-size: 12px; }
.artifact__text { white-space: pre-wrap; overflow-wrap: anywhere; }
.source {
  display: grid; gap: 4px; text-align: left; padding: 8px; border: 1px solid var(--app-surface-border);
  border-radius: 7px; background: var(--app-elevated-soft-bg); cursor: pointer; color: var(--el-text-color-regular);
}
.source:hover { border-color: var(--el-color-primary-light-5); }
.source__title { font-weight: 600; color: var(--el-color-primary); display: flex; align-items: center; gap: 4px; }
.source__excerpt { line-height: 1.5; font-size: 12px; }
.artifact__table { width: 100%; min-width: 0; }
.metrics { margin: 0; display: grid; gap: 5px; }
.metrics div, .draft-actions { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.metrics dt { color: var(--app-text-muted); }
.metrics dd { margin: 0; text-align: right; }
.draft-summary { display: grid; gap: 4px; }
.draft-summary strong { color: var(--app-text-title); font-size: 20px; font-variant-numeric: tabular-nums; }
.artifact__body > .el-button { justify-self: start; }
</style>
