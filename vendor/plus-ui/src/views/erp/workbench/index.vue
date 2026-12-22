<template>
  <div class="erp-page app-container workbench">
    <ErpPageHeader title="智能工作台" description="在同一会话中查询单据、核对条款并确认采购草稿。">
      <template #actions>
        <span class="connection" :class="{ 'is-online': connected }">
          <span class="connection__dot"></span>{{ connectionLabel }}
        </span>
        <el-button :icon="Plus" :disabled="busy || confirming" @click="newSession">新会话</el-button>
      </template>
    </ErpPageHeader>

    <div class="workbench-body">
      <nav class="mobile-nav" aria-label="工作台区域">
        <button v-for="panel in panels" :key="panel.value" type="button" :aria-pressed="mobilePanel === panel.value"
          @click="mobilePanel = panel.value">{{ panel.label }}</button>
      </nav>

      <div class="workbench-layout">
        <aside class="wb-panel context-panel" :class="{ 'mobile-visible': mobilePanel === 'context' }" aria-label="业务上下文">
          <div class="panel-header"><h2>业务上下文</h2></div>
          <div class="panel-scroll context-scroll">
            <el-segmented v-model="contextTab" :options="contextTabs" size="small" block />
            <div v-if="contextTab === 'todo'" class="context-list">
              <button v-for="todo in visibleTodos" :key="todo.path" type="button" class="context-row" @click="go(todo.path)">
                <el-icon><component :is="todo.icon" /></el-icon>
                <span>{{ todo.label }}</span>
                <strong :class="{ attention: todo.count > 0 }">{{ todo.count }}</strong>
              </button>
              <p v-if="!visibleTodos.length" class="empty-text">当前账号没有待办入口。</p>
            </div>
            <div v-else-if="contextTab === 'order'" class="context-list">
              <button v-for="order in orders" :key="order.id" type="button" class="context-row is-record"
                :aria-pressed="anchor?.kind === 'order' && anchor.label === order.orderNo"
                @click="selectAnchor({ kind: 'order', label: order.orderNo, prompt: '采购订单 ' + order.orderNo })">
                <el-icon><Tickets /></el-icon>
                <span>{{ order.orderNo }}<small>{{ statusText(order.status) }} · {{ money(order.totalAmount, order.currency) }}</small></span>
              </button>
              <p v-if="!orders.length" class="empty-text">暂无可见采购订单。</p>
            </div>
            <div v-else class="context-list">
              <button v-for="supplier in suppliers" :key="supplier.id" type="button" class="context-row is-record"
                :aria-pressed="anchor?.kind === 'supplier' && anchor.label === supplier.supplierName"
                @click="selectAnchor({ kind: 'supplier', label: supplier.supplierName, prompt: '供应商 ' + supplier.id })">
                <el-icon><OfficeBuilding /></el-icon>
                <span>{{ supplier.supplierName }}<small>{{ supplier.supplierCode }} · {{ supplier.currency || 'CNY' }}</small></span>
              </button>
              <p v-if="!suppliers.length" class="empty-text">暂无可见供应商。</p>
            </div>
          </div>
        </aside>

        <section class="wb-panel conversation" :class="{ 'mobile-visible': mobilePanel === 'chat' }" aria-label="业务对话">
          <div class="panel-header">
            <h2>业务对话</h2>
            <el-tag v-if="anchor" closable effect="plain" @close="anchor = null">{{ anchor.label }}</el-tag>
          </div>
          <div ref="streamRef" class="panel-scroll messages" role="log" aria-label="会话消息">
            <div v-if="!messages.length" class="welcome">
              <span class="welcome__icon"><el-icon><ChatDotRound /></el-icon></span>
              <h3>先查一项业务，或核对一条规定</h3>
              <div class="suggestions">
                <button v-for="suggestion in suggestions" :key="suggestion.label" type="button" @click="ask(suggestion.question)">
                  <el-icon><component :is="suggestion.icon" /></el-icon>
                  <span><strong>{{ suggestion.label }}</strong><small>{{ suggestion.caption }}</small></span>
                  <el-icon class="suggestion-arrow"><ArrowRight /></el-icon>
                </button>
              </div>
            </div>
            <article v-for="(message, index) in messages" v-else :key="index" class="message" :class="message.role">
              <span class="message__role">{{ message.role === 'user' ? '你' : '助理' }}</span>
              <p v-if="message.content" class="message__text" :class="{ 'message-error': message.status === 'failed' }">{{ message.content }}</p>
              <p v-else-if="message.status === 'running'" class="message__text pending" aria-live="polite">正在处理</p>
              <ul v-if="message.steps?.length" class="steps" aria-label="查询进度">
                <li v-for="(step, i) in message.steps" :key="i">
                  <span :class="`step-${step.status}`"></span>{{ toolLabel(step.name) }}
                  <small>{{ stepStatuses[step.status] ?? '处理中' }}</small>
                </li>
              </ul>
              <el-button v-if="message.auditId" class="message-audit" size="small" link type="primary" @click="openAudit">
                查看本轮审计
              </el-button>
            </article>
          </div>
          <form class="composer" @submit.prevent="send">
            <el-input v-model="input" type="textarea" :autosize="{ minRows: 2, maxRows: 5 }" maxlength="4000"
              placeholder="询问制度、采购单、库存，或描述要生成的采购草稿" aria-label="输入问题" @keydown="onInputKey" />
            <div class="composer__bar">
              <span>Enter 发送 · Shift + Enter 换行</span>
              <el-button v-if="busy" :disabled="!activeRun || cancelling" plain @click="cancel">停止生成</el-button>
              <el-button v-else native-type="submit" type="primary" :icon="Promotion" :disabled="!input.trim()">发送</el-button>
            </div>
          </form>
        </section>

        <aside class="wb-panel evidence-panel" :class="{ 'mobile-visible': mobilePanel === 'evidence' }" aria-label="会话产物与审计">
          <div class="panel-header">
            <h2>会话记录</h2>
            <el-button v-if="recordTab === 'audit'" link :loading="auditLoading" :icon="Refresh" @click="loadAudit">刷新</el-button>
          </div>
          <div class="evidence-tabs">
            <el-segmented v-model="recordTab" :options="recordTabs" block size="small" />
          </div>
          <div class="panel-scroll evidence-scroll">
            <template v-if="recordTab === 'artifacts'">
              <p v-if="!artifacts.length" class="empty-text">查询后可在这里打开条款、核对金额或确认采购草稿。</p>
              <ArtifactCard v-for="artifact in artifacts" :key="artifact.id" :artifact="artifact" @toggle="artifact.open = !artifact.open"
                @citation="showClause" @draft="openDraft(artifact)" @order="openOrder" />
            </template>
            <template v-else>
              <p v-if="auditError" class="empty-text message-error">{{ auditError }}</p>
              <p v-else-if="auditLoading && !auditRows.length" class="empty-text">正在加载审计记录。</p>
              <p v-else-if="!auditRows.length" class="empty-text">此会话暂无审计记录。</p>
              <article v-for="row in auditRows" :key="row.id" class="audit-row">
                <div><strong>{{ auditLabel(row.event) }}</strong><time>{{ formatTime(row.create_time) }}</time></div>
                <p>{{ row.question }}</p>
                <small v-if="row.tool_name">{{ row.tool_name.split(',').map(toolLabel).join('、') }}</small>
                <small v-if="row.hit_docs">条款块 {{ row.hit_docs }}</small>
                <el-button v-if="row.order_no" size="small" link type="primary" @click="openOrder(row.order_no)">{{ row.order_no }}</el-button>
              </article>
            </template>
          </div>
        </aside>
      </div>
    </div>

    <el-dialog v-model="clauseOpen" title="条款原文" width="min(620px, calc(100vw - 28px))" append-to-body>
      <div v-if="clause" class="clause">
        <h3>{{ clause.doc_title }}</h3>
        <p class="empty-text">{{ clause.doc_code }} · {{ clause.clause_path || clause.clause_no }}<span v-if="clause.page_no"> · 第 {{ clause.page_no }} 页</span></p>
        <p class="clause__text">{{ clause.content }}</p>
      </div>
      <p v-else class="empty-text">{{ clauseError || '正在读取条款。' }}</p>
    </el-dialog>

    <el-dialog v-model="draftOpen" title="核对采购草稿" width="min(720px, calc(100vw - 28px))"
      :close-on-click-modal="false" :close-on-press-escape="!confirming" :show-close="!confirming" append-to-body>
      <template v-if="activeDraft">
        <div class="approval-summary">
          <span>供应商 <strong>{{ activeDraft.block.summary.supplierName }}</strong></span>
          <span>下单日期 <strong>{{ activeDraft.block.summary.orderDate }}</strong></span>
          <span v-if="activeDraft.block.summary.expectDate">期望到货 <strong>{{ activeDraft.block.summary.expectDate }}</strong></span>
        </div>
        <el-table :data="quote?.items || activeDraft.block.items" size="small" max-height="240" border>
          <el-table-column prop="itemName" label="物料" min-width="140" show-overflow-tooltip />
          <el-table-column prop="qty" label="数量" width="80" align="right" />
          <el-table-column prop="price" label="单价" width="95" align="right" />
          <el-table-column prop="amount" label="原币金额" width="110" align="right" />
        </el-table>
        <div class="approval-total">
          <label v-if="activeDraft.block.summary.currency !== 'CNY'" class="rate-field">
            {{ activeDraft.block.summary.currency }} 兑人民币汇率
            <el-input-number v-model="rateInput" aria-label="原币兑人民币汇率" :precision="6" :min="0.000001"
              :max="999999999999.999999" :step="0.01" :disabled="confirming" controls-position="right" />
          </label>
          <div>
            <span>原币合计</span><strong>{{ money(activeDraft.block.summary.totalAmount, activeDraft.block.summary.currency) }}</strong>
          </div>
          <div>
            <span>人民币合计</span><strong>{{ quote ? money(quote.amountBase) : '—' }}</strong>
          </div>
        </div>
        <p v-if="previewLoading" class="empty-text">正在核对金额。</p>
        <p v-else-if="draftError" class="empty-text message-error">{{ draftError }}</p>
        <p v-else class="empty-text">确认后创建一张待审核的采购单。</p>
      </template>
      <template #footer>
        <el-button :disabled="confirming" @click="draftOpen = false">返回</el-button>
        <el-button type="primary" :loading="confirming" :disabled="!quote || previewLoading" @click="confirmDraft">确认建单</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="ErpWorkbench" lang="ts">
import { ArrowRight, Box, ChatDotRound, Document, OfficeBuilding, Plus, Promotion, Refresh, Tickets, Warning } from '@element-plus/icons-vue';
import { listPo } from '@/api/erp/po';
import type { PoOrderVO } from '@/api/erp/po/types';
import { listSupplier } from '@/api/erp/supplier';
import type { SupplierVO } from '@/api/erp/supplier/types';
import { getDashboard } from '@/api/erp/dashboard';
import type { DashboardSummary } from '@/api/erp/dashboard';
import { useUserStore } from '@/store/modules/user';
import { checkPermi } from '@/utils/permission';
import { getToken } from '@/utils/auth';
import ArtifactCard from './ArtifactCard.vue';
import { assistantRequest, chatEvents } from './api';
import { money } from './types';
import type { Artifact, AuditRow, ClauseRecord, Confirmation, DraftBlock, DraftPreview, ErpId, Message } from './types';

type Anchor = { kind: 'order' | 'supplier'; label: string; prompt: string };
type DraftArtifact = Artifact & { block: DraftBlock };

const router = useRouter();
const userStore = useUserStore();
const storageKey = `erp.workbench.session.${userStore.userId}`;
const sessionId = ref(sessionStorage.getItem(storageKey) || crypto.randomUUID());
const panels = [{ label: '对话', value: 'chat' }, { label: '业务上下文', value: 'context' }, { label: '会话记录', value: 'evidence' }] as const;
const mobilePanel = ref<(typeof panels)[number]['value']>('chat');
const contextTabs = [{ label: '待办', value: 'todo' }, { label: '采购单', value: 'order' }, { label: '供应商', value: 'supplier' }];
const contextTab = ref('todo');
const recordTabs = [{ label: '产物', value: 'artifacts' }, { label: '审计', value: 'audit' }];
const recordTab = ref('artifacts');
const input = ref('');
const busy = ref(false);
const cancelling = ref(false);
const activeRun = ref('');
const connected = ref(false);
const connectionLabel = ref('正在连接');
const stepStatuses: Record<string, string> = { ok: '已完成', needs_input: '待补充', error: '失败', cancelled: '已停止' };
const anchor = ref<Anchor>();
const messages = ref<Message[]>([]);
const artifacts = ref<Artifact[]>([]);
const orders = ref<PoOrderVO[]>([]);
const suppliers = ref<SupplierVO[]>([]);
const dashboard = ref<Partial<DashboardSummary>>({});
const streamRef = ref<HTMLElement>();
const auditRows = ref<AuditRow[]>([]);
const auditError = ref('');
const auditLoading = ref(false);
const clause = ref<ClauseRecord>();
const clauseOpen = ref(false);
const clauseError = ref('');
const activeDraft = ref<DraftArtifact>();
const draftOpen = ref(false);
const quote = ref<DraftPreview>();
const rateInput = ref<number>();
const draftError = ref('');
const confirming = ref(false);
const previewLoading = ref(false);
let artifactSeq = 0;
let controller: AbortController | undefined;

const suggestions = [
  { label: '核对合同条款', caption: '查看逾期交货的约定', question: '采购框架合同对逾期交货有什么约定？', icon: Document },
  { label: '查看待入库采购单', caption: '按交期核对超期订单', question: '有哪些采购订单已超期未入库？', icon: Tickets },
  { label: '查询物料库存', caption: '区分账面、锁定和可用', question: '物料 1000001 的账面、已锁定和可用库存各是多少？', icon: Box },
  { label: '生成采购草稿', caption: '确认前可核对币种和金额', question: '请生成采购草稿：供应商 3000002，物料 1000003，数量 20，单价 3.50。', icon: Plus }
];
const visibleTodos = computed(() => [
  { label: '超期未入库', count: dashboard.value.overdueReceiptLines ?? 0, path: '/erp/po', icon: Warning },
  { label: '待审核采购单', count: dashboard.value.poStatus?.['0'] ?? 0, path: '/erp/po', icon: Tickets },
  { label: '待过账入库单', count: dashboard.value.receiptDraft ?? 0, path: '/erp/receipt', icon: Box },
  { label: '待审核销售单', count: dashboard.value.soStatus?.['0'] ?? 0, path: '/erp/so', icon: Tickets },
  { label: '待过账出库单', count: dashboard.value.shipmentDraft ?? 0, path: '/erp/shipment', icon: Box },
  { label: '库存预警', count: dashboard.value.stockAlertCount ?? 0, path: '/erp/stockAlert', icon: Warning }
].filter((todo) => canOpen(todo.path)));

const canOpen = (path: string) => router.getRoutes().some((route) => route.path === path);
const go = (path: string) => { if (canOpen(path)) router.push(path); };
const openOrder = (orderNo: string) => {
  if (canOpen('/erp/po')) router.push({ path: '/erp/po', query: { orderNo } });
};
const statusText = (status: string) =>
  ({ '0': '草稿', '1': '已审核', '2': '部分入库', '3': '全部入库', '4': '已关闭' })[status] ?? status;
const formatTime = (value: string) => value?.replace('T', ' ').slice(0, 19);
const auditLabel = (event: AuditRow['event']) => ({ chat: '对话完成', cancelled: '停止生成', confirmed: '人工确认' })[event];
const toolNames: Record<string, string> = {
  search_docs: '检索条款', get_doc_snippet: '读取原文', query_purchase_orders: '查询采购单',
  query_order_detail: '核对单据明细', query_stock: '查询库存', get_supplier_profile: '查询供应商',
  get_kpi: '汇总业务指标', create_po_draft: '生成采购草稿', confirm_purchase_order: '人工确认建单'
};
const toolLabel = (name: string) => toolNames[name] || name;
const messageOf = (error: unknown) => error instanceof Error ? error.message : '操作未完成，请重试';
const saveSession = () => sessionStorage.setItem(storageKey, sessionId.value);

function scrollToBottom() {
  nextTick(() => {
    if (streamRef.value) streamRef.value.scrollTop = streamRef.value.scrollHeight;
  });
}

function selectAnchor(next: Anchor) {
  anchor.value = next;
  mobilePanel.value = 'chat';
}

function newSession() {
  sessionId.value = crypto.randomUUID();
  saveSession();
  messages.value = [];
  artifacts.value = [];
  auditRows.value = [];
  auditError.value = '';
  anchor.value = undefined;
  recordTab.value = 'artifacts';
  mobilePanel.value = 'chat';
}

async function ask(text: string) {
  const value = text.trim();
  if (!value || busy.value) return;
  const question = anchor.value ? `对象为${anchor.value.prompt}。问题：${value}` : value;
  const reply = reactive<Message>({ role: 'assistant', content: '', status: 'running', steps: [] });
  messages.value.push({ role: 'user', content: value }, reply);
  busy.value = true;
  mobilePanel.value = 'chat';
  input.value = '';
  controller = new AbortController();
  scrollToBottom();
  try {
    await chatEvents(question, sessionId.value, controller.signal, (event) => {
      if (event.type === 'meta') {
        activeRun.value = event.runId;
        sessionId.value = event.sessionId;
        saveSession();
      } else if (event.type === 'step_start') {
        reply.steps?.push({ name: event.tool, status: 'running' });
      } else if (event.type === 'step_end') {
        const step = reply.steps?.findLast((item) => item.name === event.tool && item.status === 'running');
        if (step) { step.status = event.status; step.ms = event.ms; }
      } else if (event.type === 'done') {
        reply.content = event.reply;
        reply.status = undefined;
        reply.auditId = event.auditId;
        const completed = event.blocks.map((block) => ({ id: ++artifactSeq, block, open: block.type !== 'candidate_list' }));
        if (completed.length) artifacts.value = [...completed, ...artifacts.value].slice(0, 20);
        connected.value = true;
        connectionLabel.value = event.trace.modelUsed ? '模型辅助查询' : '取证回答';
        if (recordTab.value === 'audit') void loadAudit();
      } else if (event.type === 'error' || event.type === 'cancelled') {
        reply.content = event.message;
        reply.status = event.type === 'error' ? 'failed' : 'cancelled';
        reply.steps?.forEach((step) => { if (step.status === 'running') step.status = 'cancelled'; });
      }
      scrollToBottom();
    });
  } catch (error) {
    if (!controller.signal.aborted) {
      reply.content = messageOf(error);
      reply.status = 'failed';
    }
  } finally {
    if (reply.status === 'failed' && !input.value) input.value = value;
    activeRun.value = '';
    busy.value = false;
    cancelling.value = false;
    scrollToBottom();
  }
}

const send = () => ask(input.value);
function onInputKey(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    void send();
  }
}

async function cancel() {
  if (!activeRun.value || cancelling.value) return;
  cancelling.value = true;
  try {
    const res = await assistantRequest<{ status: string }>('/chat/cancel', { token: getToken(), runId: activeRun.value });
    if (res.status === 'finished') cancelling.value = false;
  } catch (error) {
    ElMessage.warning(messageOf(error));
    cancelling.value = false;
  }
}

async function showClause(id: ErpId) {
  clauseOpen.value = true;
  clause.value = undefined;
  clauseError.value = '';
  try { clause.value = await assistantRequest<ClauseRecord>(`/citations/${encodeURIComponent(id)}`); }
  catch (error) { clauseError.value = messageOf(error); }
}

async function loadAudit() {
  if (auditLoading.value) return;
  const forSession = sessionId.value;
  auditLoading.value = true;
  auditError.value = '';
  try {
    const result = await assistantRequest<{ rows: AuditRow[] }>(`/audit/${encodeURIComponent(forSession)}`);
    if (sessionId.value === forSession) auditRows.value = result.rows;
  } catch (error) {
    if (sessionId.value === forSession) auditError.value = messageOf(error);
  } finally {
    auditLoading.value = false;
  }
}

function openAudit() {
  mobilePanel.value = 'evidence';
  recordTab.value = 'audit';
  void loadAudit();
}
watch(recordTab, (tab) => { if (tab === 'audit') void loadAudit(); });

function openDraft(artifact: Artifact) {
  if (artifact.block.type !== 'draft') return;
  activeDraft.value = artifact as DraftArtifact;
  rateInput.value = Number(artifact.block.summary.exchangeRate);
  draftOpen.value = true;
}

watch([draftOpen, activeDraft, rateInput], ([open, draft, rate], _, clean) => {
  quote.value = undefined;
  draftError.value = '';
  if (!open || !draft) return;
  if (!rate || !Number.isFinite(rate)) {
    draftError.value = '请填写有效汇率。';
    return;
  }
  previewLoading.value = true;
  const request = new AbortController();
  const timer = window.setTimeout(async () => {
    try {
      const result = await assistantRequest<DraftPreview>('/draft/preview', {
        token: getToken(), draftToken: draft.block.confirmToken, exchangeRate: rate
      }, request.signal);
      if (!request.signal.aborted) quote.value = result;
    } catch (error) {
      if (!request.signal.aborted) draftError.value = messageOf(error);
    } finally {
      if (!request.signal.aborted) previewLoading.value = false;
    }
  }, 180);
  clean(() => {
    window.clearTimeout(timer);
    request.abort();
    previewLoading.value = false;
  });
});

async function confirmDraft() {
  if (!activeDraft.value || !quote.value || confirming.value || previewLoading.value) return;
  const draft = activeDraft.value;
  confirming.value = true;
  draftError.value = '';
  try {
    draft.confirmation = await assistantRequest<Confirmation>('/draft/confirm', {
      token: getToken(), draftToken: draft.block.confirmToken, exchangeRate: quote.value.exchangeRate
    });
    draftOpen.value = false;
    ElMessage.success(`已创建采购单 ${draft.confirmation.orderNo}`);
    await loadContext();
    if (recordTab.value === 'audit') await loadAudit();
  } catch (error) {
    draftError.value = messageOf(error);
  } finally {
    confirming.value = false;
  }
}

async function loadContext() {
  await Promise.allSettled([
    getDashboard().then((response) => { dashboard.value = response.data; }),
    checkPermi(['erp:po:list']) && listPo({ pageNum: 1, pageSize: 8 }).then((response) => { orders.value = response.data.rows; }),
    checkPermi(['erp:supplier:list']) && listSupplier({ pageNum: 1, pageSize: 8 }).then((response) => { suppliers.value = response.data.rows; })
  ]);
}

onMounted(async () => {
  saveSession();
  void loadContext();
  const current = sessionId.value;
  const results = await Promise.allSettled([
    assistantRequest<{ llm: string; db: string }>('/health'),
    assistantRequest<{ messages: Message[] }>(`/sessions/${encodeURIComponent(current)}`)
  ]);
  const health = results[0];
  connected.value = health.status === 'fulfilled' && health.value.db.startsWith('ok');
  if (health.status === 'fulfilled' && connected.value) {
    connectionLabel.value = '助理已连接';
  } else {
    connectionLabel.value = '助理未就绪';
  }
  const history = results[1];
  if (history.status === 'fulfilled' && current === sessionId.value && !messages.value.length) {
    messages.value = history.value.messages;
    scrollToBottom();
  }
});

onBeforeUnmount(() => controller?.abort());
</script>

<style scoped>
.workbench { --wb-border: var(--app-surface-border); --wb-soft: var(--app-elevated-soft-bg); --wb-muted: var(--app-text-muted); }
.connection { display: inline-flex; align-items: center; gap: 7px; color: var(--wb-muted); padding: 0 6px; font-size: 13px; }
.connection__dot { width: 7px; height: 7px; border-radius: 50%; background: var(--el-color-info); }
.connection.is-online .connection__dot { background: var(--el-color-success); }
.workbench-body { container-type: inline-size; min-width: 0; }
.workbench-layout { display: grid; grid-template-columns: minmax(196px, 230px) minmax(325px, 1fr) minmax(240px, 310px); gap: 12px; }
.wb-panel {
  min-width: 0; height: clamp(535px, calc(100dvh - 215px), 880px); display: flex; flex-direction: column;
  border: 1px solid var(--wb-border); border-radius: var(--app-radius-lg); background: var(--app-surface-bg);
  box-shadow: var(--app-shadow-sm);
}
.panel-header {
  display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 54px;
  padding: 10px 14px; border-bottom: 1px solid var(--wb-border);
}
.panel-header h2 { font-size: 14px; font-weight: 700; margin: 0; color: var(--app-text-title); }
.panel-header .el-tag { max-width: 68%; overflow: hidden; }
.panel-scroll { flex: 1; min-height: 0; overflow: auto; scrollbar-width: thin; }
.context-scroll, .evidence-scroll { padding: 12px; }
.context-list, .evidence-scroll { display: flex; flex-direction: column; gap: 7px; }
.context-list { margin-top: 10px; }
.context-row {
  display: flex; align-items: center; gap: 8px; min-height: 40px; width: 100%; padding: 8px; text-align: left;
  border: 1px solid transparent; border-radius: 8px; background: var(--wb-soft); color: var(--el-text-color-primary); cursor: pointer;
}
.context-row:hover, .context-row[aria-pressed='true'] { border-color: var(--el-color-primary-light-5); background: var(--el-color-primary-light-9); }
.context-row > .el-icon { color: var(--el-color-primary); }
.context-row > span { flex: 1; min-width: 0; overflow-wrap: anywhere; font-size: 13px; }
.context-row strong { color: var(--wb-muted); font-variant-numeric: tabular-nums; }
.context-row strong.attention { color: var(--el-color-warning-dark-2); }
.context-row small { display: block; color: var(--wb-muted); font-size: 11px; margin-top: 2px; }
.messages { padding: 16px clamp(14px, 2vw, 26px); }
.welcome { max-width: 510px; margin: 14px auto; }
.welcome__icon {
  display: inline-grid; place-items: center; width: 44px; height: 44px; border-radius: 12px;
  background: var(--el-color-primary-light-9); color: var(--el-color-primary); font-size: 24px;
}
.welcome h3 { margin: 13px 0 16px; font-size: 17px; color: var(--app-text-title); }
.suggestions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.suggestions button {
  display: flex; align-items: center; justify-content: space-between; gap: 7px; padding: 10px; min-height: 66px;
  border: 1px solid var(--wb-border); border-radius: 10px; background: var(--wb-soft); text-align: left; cursor: pointer;
  color: var(--app-text-title);
}
.suggestions button:hover { border-color: var(--el-color-primary-light-5); }
.suggestions button > span { flex: 1; min-width: 0; }
.suggestions strong { display: block; font-size: 13px; }
.suggestions small { display: block; color: var(--wb-muted); font-size: 11px; margin-top: 3px; line-height: 1.45; }
.suggestions .el-icon { color: var(--el-color-primary); }
.suggestion-arrow { display: none; }
.message { display: grid; gap: 5px; justify-items: start; margin-bottom: 16px; }
.message.user { justify-items: end; }
.message__role { color: var(--wb-muted); font-size: 12px; padding: 0 2px; }
.message__text {
  margin: 0; max-width: 100%; padding: 10px 13px; border-radius: 10px; background: var(--wb-soft);
  white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.65;
}
.user .message__text { background: var(--el-color-primary-light-9); }
.message-audit { margin-left: 4px; }
.pending { color: var(--wb-muted); }
.message-error { color: var(--el-color-danger); }
.steps { margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 5px; list-style: none; }
.steps li { border: 1px solid var(--wb-border); border-radius: 6px; padding: 4px 6px; font-size: 11px; }
.steps li span { display: inline-block; width: 6px; height: 6px; margin-right: 3px; border-radius: 50%; background: var(--el-color-info); }
.steps li .step-ok { background: var(--el-color-success); }
.steps li .step-needs_input { background: var(--el-color-warning); }
.steps li .step-error { background: var(--el-color-danger); }
.steps li small { color: var(--wb-muted); margin-left: 3px; }
.composer { padding: 10px 13px; border-top: 1px solid var(--wb-border); }
.composer__bar { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 8px; }
.composer__bar > span { color: var(--wb-muted); font-size: 11px; }
.evidence-tabs { padding: 10px 12px 0; }
.empty-text { color: var(--el-text-color-secondary); margin: 6px 0; line-height: 1.6; font-size: 13px; }
.empty-text.message-error { color: var(--el-color-danger); }
.audit-row { border: 1px solid var(--wb-border); padding: 8px; border-radius: 8px; font-size: 12px; overflow-wrap: anywhere; }
.audit-row > div { display: flex; align-items: baseline; flex-wrap: wrap; gap: 5px; justify-content: space-between; }
.audit-row time, .audit-row small { color: var(--wb-muted); font-size: 11px; }
.audit-row p { margin: 6px 0; line-height: 1.45; }
.audit-row small { display: block; }
.clause h3 { margin: 0; }
.clause__text { line-height: 1.75; white-space: pre-wrap; }
.approval-summary, .approval-total { display: flex; flex-wrap: wrap; gap: 12px 20px; align-items: center; margin-bottom: 12px; }
.approval-summary span, .approval-total span { color: var(--el-text-color-secondary); }
.approval-total { margin: 12px 0 4px; justify-content: space-between; }
.approval-total > div, .rate-field { display: grid; gap: 4px; }
.approval-total strong { font-size: 19px; color: var(--app-text-title); }
.mobile-nav { display: none; }
@container (max-width: 1050px) {
  .workbench-layout { grid-template-columns: 194px minmax(0, 1fr); }
  .evidence-panel { grid-column: 1 / -1; height: auto; min-height: 170px; max-height: 420px; }
}
@container (max-width: 680px) {
  .mobile-nav { display: flex; gap: 6px; margin-bottom: 8px; }
  .mobile-nav button {
    flex: 1; cursor: pointer; padding: 8px 4px; background: var(--wb-soft); border: 1px solid var(--wb-border);
    border-radius: 7px; color: var(--el-text-color-primary);
  }
  .mobile-nav button[aria-pressed='true'] { color: var(--el-color-primary); border-color: var(--el-color-primary-light-5); }
  .workbench-layout { display: block; }
  .wb-panel { display: none; height: clamp(470px, 68dvh, 670px); }
  .wb-panel.mobile-visible { display: flex; }
  .suggestions { grid-template-columns: 1fr; }
  .suggestions button { min-height: 48px; }
  .suggestion-arrow { display: inline-flex; }
}
</style>
