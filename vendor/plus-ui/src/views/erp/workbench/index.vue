<template>
  <div class="workbench">
    <!-- ---------------- 左栏：上下文选择器 ---------------- -->
    <aside class="wb-left" :class="{ narrow: leftNarrow }">
      <div class="wb-tabs">
        <div v-for="t in TABS" :key="t.key" class="wb-tab" :class="{ active: tab === t.key }" @click="tab = t.key">
          {{ t.label }}
        </div>
      </div>

      <!-- 待办 -->
      <div v-if="tab === 'todo'" class="wb-panel">
        <div class="wb-section-title">今日待办 <span class="muted">{{ todos.length }}</span></div>
        <div v-for="t in todos" :key="t.key" class="wb-item" @click="pickAnchor(t.anchor, t.label)">
          <span class="dot" :class="t.level"></span>
          <div class="wb-item-main">
            <div class="wb-item-title">{{ t.label }}</div>
            <div class="wb-item-meta">{{ t.desc }}</div>
          </div>
          <span class="wb-count">{{ t.count }}</span>
        </div>
        <div v-if="!todos.length" class="wb-empty">暂无待办</div>
      </div>

      <!-- 单据 -->
      <div v-else-if="tab === 'order'" class="wb-panel">
        <div class="wb-section-title">采购订单（最近）</div>
        <div v-for="o in orders" :key="o.id" class="wb-item" @click="pickAnchor({ type: 'order', id: o.id, label: o.orderNo }, o.orderNo)">
          <div class="wb-item-main">
            <div class="wb-item-title">{{ o.orderNo }}</div>
            <div class="wb-item-meta">{{ statusText(o.status) }} · {{ o.currency }} {{ o.totalAmount }}</div>
          </div>
        </div>
        <div v-if="!orders.length" class="wb-empty">加载中…</div>
      </div>

      <!-- 供应商 -->
      <div v-else class="wb-panel">
        <div class="wb-section-title">供应商</div>
        <div v-for="s in suppliers" :key="s.id" class="wb-item" @click="pickAnchor({ type: 'supplier', id: s.id, label: s.supplierName }, s.supplierName)">
          <div class="wb-item-main">
            <div class="wb-item-title">{{ s.supplierName }}</div>
            <div class="wb-item-meta">等级 {{ s.level }} · 账期 {{ s.paymentDays }}天</div>
          </div>
        </div>
      </div>

      <div class="wb-skills">
        <div class="wb-section-title">快捷技能</div>
        <div class="skill-grid">
          <button v-for="s in SKILLS" :key="s.key" class="skill-btn" @click="runSkill(s)">{{ s.label }}</button>
        </div>
      </div>

      <div class="wb-recent">
        <div class="wb-section-title">最近对象</div>
        <div v-for="r in recent" :key="r.key" class="wb-recent-item" @click="pickAnchor(r.anchor, r.label)">
          · {{ r.label }}
        </div>
        <div v-if="!recent.length" class="wb-empty">点选左侧对象后会记录在这里</div>
      </div>
    </aside>

    <!-- ---------------- 中栏：对话 ---------------- -->
    <main class="wb-center">
      <div class="wb-center-head">
        <div v-if="anchor" class="anchor-chip">
          上下文：{{ anchor.label }}
          <span class="chip-x" @click="anchor = null">×</span>
        </div>
        <div v-else class="anchor-empty">未选择上下文，可直接提问</div>
        <el-button text size="small" @click="newSession">新会话</el-button>
      </div>

      <div ref="streamRef" class="wb-messages">
        <div v-if="!messages.length" class="wb-welcome">
          <h3>业务员智能工作台</h3>
          <p class="muted">从左边挑一个待办，或直接问一句话。</p>
          <div class="examples">
            <button v-for="q in EXAMPLES" :key="q" class="example" @click="ask(q)">{{ q }}</button>
          </div>
        </div>

        <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
          <div class="bubble">
            <div class="bubble-text">{{ m.text }}</div>

            <!-- 工具步骤条 -->
            <div v-if="m.steps && m.steps.length" class="steps">
              <span v-for="(s, si) in m.steps" :key="si" class="step" :class="s.status">
                <span class="step-icon">{{ s.status === 'running' ? '●' : s.status === 'ok' ? '✓' : '✗' }}</span>
                {{ s.label }}<span v-if="s.ms" class="muted"> {{ s.ms }}ms</span>
              </span>
            </div>

            <div v-if="m.error" class="msg-error">{{ m.error }}</div>
            <div v-if="m.cancelled" class="msg-cancelled">已取消</div>
            <div v-if="m.role === 'assistant' && m.runId && !m.cancelled" class="msg-actions">
              <el-button size="small" text type="warning" @click="cancelGenerate(m)">取消生成</el-button>
            </div>
          </div>
        </div>
      </div>

      <div class="wb-composer">
        <div class="chips">
          <button v-for="c in suggestionChips" :key="c" class="chip" @click="ask(c)">{{ c }}</button>
        </div>
        <div class="composer-row">
          <el-input
            v-model="input"
            type="textarea"
            :rows="2"
            resize="none"
            placeholder="问点什么，或从左边点一个对象…（Enter 发送，Shift+Enter 换行）"
            @keydown.enter.exact.prevent="send"
          />
          <el-button type="primary" :loading="busy" class="send-btn" @click="send">发送</el-button>
        </div>
        <div class="muted tiny">
          助理 {{ agentStatus }} · 引用与表格出现在右侧
        </div>
      </div>
    </main>

    <!-- ---------------- 右栏：产物 ---------------- -->
    <aside class="wb-right">
      <div class="wb-right-head">
        <span>产物 {{ groups.length }} 组</span>
        <el-button text size="small" :disabled="!groups.length" @click="groups = []">清空</el-button>
      </div>

      <div class="wb-artifacts">
        <div v-if="!groups.length" class="wb-empty big">
          表格、引用、草稿会显示在这里
        </div>

        <div v-for="g in groups" :key="g.id" class="group">
          <div class="group-head" @click="toggleGroup(g)">
            <span class="caret">{{ g.collapsed ? '▸' : '▾' }}</span>
            <span class="group-title">{{ g.title }}</span>
            <span class="group-type">{{ g.kind }}</span>
            <span class="group-x" @click.stop="removeGroup(g)">×</span>
          </div>

          <div v-show="!g.collapsed" class="group-body">
            <!-- 表格 -->
            <el-table v-if="g.block.type === 'table'" :data="g.block.rows" size="small" border max-height="260">
              <el-table-column
                v-for="c in g.block.columns"
                :key="c"
                :prop="c"
                :label="columnLabel(c)"
                show-overflow-tooltip
              />
            </el-table>

            <!-- 引用列表 -->
            <div v-else-if="g.block.type === 'citation_list'">
              <div v-for="(it, ii) in g.block.items" :key="ii" class="citation">
                <div class="citation-head">
                  《{{ it.docTitle }}》{{ it.clauseNo }}
                  <span class="muted">{{ it.page ? `第 ${it.page} 页` : '' }}</span>
                </div>
                <div class="citation-body">{{ it.snippet }}</div>
              </div>
            </div>

            <!-- 单条引用 -->
            <div v-else-if="g.block.type === 'citation'" class="citation">
              <div class="citation-head">《{{ g.block.docTitle }}》{{ g.block.clauseNo }}</div>
              <div class="citation-body">{{ g.block.text }}</div>
            </div>

            <!-- 指标 -->
            <div v-else-if="g.block.type === 'kpi'" class="kpi-grid">
              <div v-for="(it, ki) in g.block.items" :key="ki" class="kpi-cell">
                <div class="kpi-label">{{ it.label }}</div>
                <div class="kpi-value">{{ it.value }}</div>
              </div>
            </div>

            <!-- 草稿 -->
            <div v-else-if="g.block.type === 'draft'" class="draft">
              <div class="draft-summary">
                {{ g.block.summary?.supplierName }} · {{ g.block.summary?.currency }}
                {{ g.block.summary?.totalAmount }}
                <span v-if="g.block.summary?.exchangeRate"> · 汇率 {{ g.block.summary.exchangeRate }} · 本位币 ¥{{ g.block.summary.amountBase }}</span>
              </div>
              <el-table :data="g.block.items" size="small" border max-height="180">
                <el-table-column prop="itemName" label="物料" show-overflow-tooltip />
                <el-table-column prop="qty" label="数量" width="80" />
                <el-table-column prop="price" label="单价" width="80" />
              </el-table>
              <div v-if="g.block.summary?.currency && g.block.summary.currency !== 'CNY' && !g.block.confirmed" class="draft-rate">
                <span class="tiny">汇率（确认前可改）</span>
                <el-input-number v-model="g.block.rateInput" :disabled="g.block.confirming" :min="0.0001" :precision="4" :step="0.01" size="small" controls-position="right" />
                <span v-if="g.block.summary?.lastRate" class="muted tiny">上次使用 {{ g.block.summary.lastRate }}</span>
              </div>
              <div class="draft-actions">
                <el-button size="small" type="primary" :loading="g.block.confirming" :disabled="g.block.confirmed" @click="confirmDraft(g)">
                  {{ g.block.confirmed ? '已确认' : '确认生成采购单' }}
                </el-button>
                <span class="muted tiny">令牌有效期 {{ Math.round((g.block.expiresIn || 0) / 60) }} 分钟</span>
              </div>
            </div>

            <!-- 文本兜底 -->
            <div v-else class="plain">{{ g.block.text || g.block.title }}</div>
          </div>
        </div>
      </div>
    </aside>
  </div>
</template>

<script setup name="Workbench" lang="ts">
import { getToken } from '@/utils/auth';
import { getDashboard } from '@/api/erp/dashboard';

const AGENT_BASE = '/erp-assistant';

const TABS = [
  { key: 'todo', label: '待办' },
  { key: 'order', label: '单据' },
  { key: 'supplier', label: '供应商' }
];
const SKILLS = [
  { key: 'chase', label: '交期跟催', ask: '有哪些订单超期未入库？帮我排一下优先级' },
  { key: 'price', label: '比价', ask: '帮我对比一下同一物料不同供应商的采购价' },
  { key: 'replenish', label: '补货建议', ask: '哪些物料低于安全库存？建议补多少' },
  { key: 'contract', label: '合同核对', ask: '逾期交货合同是怎么约定的？和制度有没有冲突' }
];
const EXAMPLES = [
  '逾期交货合同怎么约定的？',
  '有哪些已审核但还没到货的订单？',
  '查询物料 ITM0001 的库存',
  '供应商001 的档案和历史订单数'
];

const tab = ref('todo');
const leftNarrow = ref(false);
const input = ref('');
const busy = ref(false);
const messages = ref<any[]>([]);
const groups = ref<any[]>([]);
const anchor = ref<any>(null);
const recent = ref<any[]>([]);
const orders = ref<any[]>([]);
const suppliers = ref<any[]>([]);
const streamRef = ref<HTMLElement>();
const agentStatus = ref('未连接');

/** 待办计数来自 /erp/dashboard/summary，首次进入拉一次 */
const dash = ref<any>({});

const todos = computed(() => [
  {
    key: 'overdue',
    label: '超期未入库',
    desc: '存在未收满明细且已过交期',
    count: dash.value.overdueReceiptLines ?? 0,
    level: 'red',
    anchor: null
  },
  {
    key: 'po-draft',
    label: '待审核采购单',
    desc: '草稿状态，等你确认',
    count: dash.value.poStatus?.['0'] ?? 0,
    level: 'amber',
    anchor: null
  },
  {
    key: 'receipt-draft',
    label: '待过账入库单',
    desc: '已建单未入库，库存未增加',
    count: dash.value.receiptDraft ?? 0,
    level: 'amber',
    anchor: null
  },
  {
    key: 'so-draft',
    label: '待审核销售单',
    desc: '草稿状态，审核后占库存',
    count: dash.value.soStatus?.['0'] ?? 0,
    level: 'amber',
    anchor: null
  },
  {
    key: 'shipment-draft',
    label: '待过账出库单',
    desc: '已建单未出库，库存未扣减',
    count: dash.value.shipmentDraft ?? 0,
    level: 'amber',
    anchor: null
  },
  {
    key: 'stock',
    label: '库存预警',
    desc: '可用量低于安全库存',
    count: dash.value.stockAlertCount ?? 0,
    level: 'red',
    anchor: null
  }
]);

const suggestionChips = computed(() => {
  if (!anchor.value) return ['今天有什么要处理的？', '逾期交货怎么约定的？'];
  if (anchor.value.type === 'order') return ['这张单为什么没入库？', '生成催货函', '看它的明细'];
  if (anchor.value.type === 'supplier') return ['这家供应商准时率如何？', '查它的历史订单'];
  return [];
});

const statusText = (s: string) =>
  ({ '0': '草稿', '1': '已审核', '2': '部分入库', '3': '全部入库', '4': '已关闭' } as any)[s] || s;

// 产物块表格的列头：后端返回的是 camelCase 字段名，直接展示对用户不友好
const COLUMN_LABELS: Record<string, string> = {
  orderNo: '单号', supplierId: '供应商', statusLabel: '状态', status: '状态',
  totalQty: '数量', totalAmount: '金额', expectDate: '期望到货', orderDate: '下单日期',
  lineNo: '行号', itemId: '物料', itemCode: '物料编码', itemName: '物料名称',
  qty: '数量', receivedQty: '已入库', price: '单价', amount: '金额',
  warehouseId: '仓库', batchNo: '批次', lockedQty: '锁定数量', currency: '币种',
};
const columnLabel = (c: string) => COLUMN_LABELS[c] || c;

// ---------------- SSE ----------------
async function ask(text: string) {
  if (!text.trim() || busy.value) return;
  const question = anchor.value ? `[上下文:${anchor.value.label}] ${text}` : text;

  messages.value.push({ role: 'user', text });
  const reply = reactive<any>({ role: 'assistant', text: '', steps: [] as any[], runId: '', cancelled: false });
  messages.value.push(reply);
  input.value = '';
  busy.value = true;
  scrollToBottom();

  try {
    const resp = await fetch(`${AGENT_BASE}/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, token: getToken(), sessionId: sessionId.value })
    });
    if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split('\n\n');
      buffer = frames.pop() || '';
      for (const frame of frames) {
        const line = frame.split('\n').find((l) => l.startsWith('data:'));
        if (!line) continue;
        handleEvent(JSON.parse(line.slice(5).trim()), reply);
      }
    }
    agentStatus.value = '已连接';
  } catch (e: any) {
    // M3-01：主动取消引起的连接结束不算「服务不可用」
    if (!reply.cancelled) reply.error = `助理服务不可用：${e.message}（先启动 assistant/run.ps1）`;
  } finally {
    reply.runId = '';
    busy.value = false;
    scrollToBottom();
  }
}

function handleEvent(ev: any, reply: any) {
  if (ev.type === 'meta') {
    reply.runId = ev.runId;
  } else if (ev.type === 'step_start') {
    reply.steps.push({ label: ev.tool, status: 'running' });
  } else if (ev.type === 'step_end') {
    const s = reply.steps.findLast((x: any) => x.label === ev.tool && x.status === 'running');
    if (s) {
      s.status = ev.status;
      s.ms = ev.ms;
    }
  } else if (ev.type === 'block') {
    addGroup(ev.block);
  } else if (ev.type === 'cancelled') {
    reply.cancelled = true;
    reply.text = reply.text || ev.message || '已取消生成，未产生回复';
    reply.runId = '';
    reply.steps = reply.steps.map((s: any) => (s.status === 'running' ? { ...s, status: 'cancelled' } : s));
  } else if (ev.type === 'done') {
    reply.text = ev.reply || '(无回复)';
    reply.runId = '';
    if (!reply.steps.length) reply.steps = ev.trace?.tools?.map((t: any) => ({ label: t.name, status: t.status, ms: t.ms })) || [];
  } else if (ev.type === 'error') {
    reply.error = ev.message;
    reply.runId = '';
  }
  scrollToBottom();
}

/** M3-01：调用服务端取消端点；不直接 abort fetch，避免任务在后台继续跑 */
async function cancelGenerate(reply: any) {
  if (!reply.runId || reply.cancelled) return;
  const runId = reply.runId;
  try {
    const resp = await fetch(`${AGENT_BASE}/chat/cancel`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token: getToken(), runId })
    });
    const body = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(body.detail || `HTTP ${resp.status}`);
    if (body.status === 'finished') proxy?.$modal.msgWarning('这次生成已经结束了');
  } catch (e: any) {
    proxy?.$modal.msgError(e.message);
  }
}

// ---------------- 产物组 ----------------
let groupSeq = 0;
function addGroup(block: any) {
  const id = ++groupSeq;
  // 外币草稿把草稿汇率作为可编辑初值（需求基线：录入时手填，带出上次值供参考）
  if (block.type === 'draft' && block.summary?.exchangeRate !== undefined) {
    block.rateInput = Number(block.summary.exchangeRate);
  }
  groups.value.push({
    id,
    title: block.title || block.type,
    kind: block.type,
    block,
    collapsed: false
  });
  // 最多同时展开 3 组
  const expanded = groups.value.filter((g) => !g.collapsed);
  if (expanded.length > 3) expanded[0].collapsed = true;
  // 超过 10 组，丢掉最早的
  if (groups.value.length > 10) groups.value.shift();
}

const toggleGroup = (g: any) => (g.collapsed = !g.collapsed);
const removeGroup = (g: any) => (groups.value = groups.value.filter((x) => x.id !== g.id));

async function confirmDraft(g: any) {
  if (g.block.confirming || g.block.confirmed) return;
  g.block.confirming = true;
  try {
    const resp = await fetch(`${AGENT_BASE}/draft/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        token: getToken(),
        draftToken: g.block.confirmToken,
        ...(g.block.rateInput !== undefined && !g.block.confirmed
          ? { exchangeRate: Number(g.block.rateInput) }
          : {})
      })
    });
    const body = await resp.json();
    if (!resp.ok) throw new Error(body.detail || '确认失败');
    g.block.confirmed = true;
    messages.value.push({ role: 'assistant', text: `采购订单已创建，单号 ID ${body.orderId}（草稿状态）` });
  } catch (e: any) {
    proxy?.$modal.msgError(e.message);
  } finally {
    g.block.confirming = false;
  }
}

// ---------------- 左栏 ----------------
const sessionId = ref(`w${Date.now()}`);

function pickAnchor(a: any, label: string) {
  if (!a) return;
  anchor.value = { ...a, label };
  const key = `${a.type}-${a.id}`;
  recent.value = [{ key, label, anchor: a }, ...recent.value.filter((r) => r.key !== key)].slice(0, 8);
}

function runSkill(s: any) {
  ask(s.ask);
}

function newSession() {
  sessionId.value = `w${Date.now()}`;
  messages.value = [];
  groups.value = [];
  anchor.value = null;
}

function scrollToBottom() {
  nextTick(() => {
    if (streamRef.value) streamRef.value.scrollTop = streamRef.value.scrollHeight;
  });
}

const send = () => ask(input.value.trim());

// ---------------- 数据（暂用真实 ERP 接口，待办计数等 C-2 接口） ----------------
async function loadSideData() {
  try {
    const { listPo } = await import('@/api/erp/po');
    const r: any = await listPo({ pageNum: 1, pageSize: 8 } as any);
    orders.value = r.data?.rows || [];
  } catch { /* ignore */ }
  try {
    const { listSupplier } = await import('@/api/erp/supplier');
    const r: any = await listSupplier({ pageNum: 1, pageSize: 20 } as any);
    suppliers.value = r.data?.rows || [];
  } catch { /* ignore */ }
}

onMounted(async () => {
  await loadSideData();
  try {
    const d: any = await getDashboard();
    dash.value = d.data || {};
  } catch {
    /* 看板数据取不到不影响对话 */
  }
  try {
    const resp = await fetch(`${AGENT_BASE}/health`);
    agentStatus.value = resp.ok ? '已连接' : '异常';
  } catch {
    agentStatus.value = '未启动';
  }
});

const { proxy } = getCurrentInstance() as any;
</script>

<style scoped>
.workbench {
  display: grid;
  grid-template-columns: 272px minmax(480px, 1fr) 360px;
  gap: 0;
  margin: -12px;
  padding: 0;
  box-sizing: border-box;
  background: var(--app-surface-bg, #fff);
  border-top: 1px solid var(--el-border-color-lighter);
}
.wb-left, .wb-center, .wb-right {
  background: var(--app-surface-bg, #fff);
  border: none;
  border-right: 1px solid var(--el-border-color-lighter);
  border-radius: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.wb-right {
  border-right: none;
}
.wb-tabs { display: flex; border-bottom: 1px solid var(--el-border-color-lighter); }
.wb-tab { flex: 1; text-align: center; padding: 8px 0; cursor: pointer; font-size: 13px; color: #666; }
.wb-tab.active { color: var(--el-color-primary); font-weight: 600; box-shadow: inset 0 -2px 0 var(--el-color-primary); }
.wb-panel { flex: 1; overflow: auto; padding: 8px; }
.wb-section-title { font-size: 12px; color: #909399; margin: 8px 4px 6px; }
.wb-item { display: flex; align-items: center; gap: 8px; padding: 8px; border-radius: 4px; cursor: pointer; }
.wb-item:hover { background: var(--el-fill-color-light); }
.wb-item-main { flex: 1; min-width: 0; }
.wb-item-title { font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.wb-item-meta { font-size: 11px; color: #909399; }
.wb-count { font-size: 12px; color: #606266; }
.dot { width: 6px; height: 6px; border-radius: 50%; flex: none; }
.dot.red { background: #f56c6c; }
.dot.amber { background: #e6a23c; }
.wb-empty { color: #c0c4cc; font-size: 12px; padding: 8px; }
.wb-empty.big { padding: 40px 16px; text-align: center; }
.wb-skills, .wb-recent { border-top: 1px solid var(--el-border-color-lighter); padding: 6px 8px; }
.skill-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.skill-btn { font-size: 12px; padding: 6px 0; border: 1px solid var(--el-border-color); border-radius: 4px; background: #fff; cursor: pointer; }
.skill-btn:hover { border-color: var(--el-color-primary); color: var(--el-color-primary); }
.wb-recent-item { font-size: 12px; color: #606266; padding: 4px; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.wb-recent-item:hover { color: var(--el-color-primary); }

.wb-center-head { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-bottom: 1px solid var(--el-border-color-lighter); }
.anchor-chip { background: var(--el-color-primary-light-9); color: var(--el-color-primary); font-size: 12px; padding: 2px 8px; border-radius: 10px; }
.chip-x { margin-left: 6px; cursor: pointer; }
.anchor-empty { font-size: 12px; color: #c0c4cc; flex: 1; }
.wb-messages { flex: 1; overflow: auto; padding: 12px; }
.wb-welcome h3 { margin: 8px 0; font-size: 15px; }
.examples { display: flex; flex-direction: column; gap: 6px; margin-top: 12px; }
.example { text-align: left; font-size: 12px; padding: 6px 10px; border: 1px dashed var(--el-border-color); border-radius: 4px; background: #fff; cursor: pointer; color: #606266; }
.example:hover { border-color: var(--el-color-primary); color: var(--el-color-primary); }
.msg { display: flex; margin-bottom: 10px; }
.msg.user { justify-content: flex-end; }
.bubble { max-width: 88%; padding: 8px 12px; border-radius: 8px; background: var(--el-fill-color-light); font-size: 13px; line-height: 1.6; }
.msg.user .bubble { background: var(--el-color-primary-light-9); }
.bubble-text { white-space: pre-wrap; }
.steps { margin-top: 6px; display: flex; flex-wrap: wrap; gap: 8px; font-size: 11px; color: #606266; }
.step.running { color: var(--el-color-primary); }
.step.error { color: #f56c6c; }
.msg-error { color: #f56c6c; font-size: 12px; margin-top: 6px; }
.msg-cancelled { color: #e6a23c; font-size: 12px; }
.msg-actions { margin-top: 4px; }
.wb-composer { border-top: 1px solid var(--el-border-color-lighter); padding: 8px 12px 10px; }
.chips { display: flex; gap: 6px; margin-bottom: 6px; flex-wrap: wrap; }
.chip { font-size: 11px; padding: 2px 8px; border-radius: 10px; border: 1px solid var(--el-border-color); background: #fff; cursor: pointer; color: #606266; }
.chip:hover { color: var(--el-color-primary); border-color: var(--el-color-primary); }
.composer-row { display: flex; gap: 8px; align-items: flex-end; }
.send-btn { height: 54px; }
.tiny { font-size: 11px; margin-top: 4px; }
.muted { color: #909399; }

.wb-right-head { display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; border-bottom: 1px solid var(--el-border-color-lighter); font-size: 12px; color: #606266; }
.wb-artifacts { flex: 1; overflow: auto; padding: 8px; }
.group { border: 1px solid var(--el-border-color-lighter); border-radius: 4px; margin-bottom: 8px; }
.group-head { display: flex; align-items: center; gap: 6px; padding: 6px 8px; background: var(--el-fill-color-lighter); font-size: 12px; cursor: pointer; }
.group-title { flex: 1; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.group-type { color: #c0c4cc; font-size: 11px; }
.group-x { color: #c0c4cc; padding: 0 2px; }
.group-x:hover { color: #f56c6c; }
.group-body { padding: 8px; font-size: 12px; }
.citation { border-left: 3px solid var(--el-color-primary-light-5); padding-left: 8px; margin-bottom: 8px; }
.citation-head { font-size: 12px; color: var(--el-color-primary); margin-bottom: 2px; }
.citation-body { font-size: 12px; color: #606266; line-height: 1.6; }
.kpi-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.kpi-cell { background: var(--el-fill-color-lighter); border-radius: 4px; padding: 6px 8px; }
.kpi-label { font-size: 11px; color: #909399; }
.kpi-value { font-size: 14px; font-weight: 600; }
.draft-summary { font-size: 12px; margin-bottom: 6px; color: #606266; }
.draft-rate { display: flex; align-items: center; gap: 8px; margin-top: 8px; }
.draft-actions { display: flex; align-items: center; justify-content: space-between; margin-top: 8px; }
.plain { color: #606266; line-height: 1.6; }
</style>
<style>
/* 工作台铺满内容区：吃掉 .app-main 的 12px 内边距，高度按布局顶部留白自适应 */
.app-main .workbench {
  height: calc(100vh - 64px);
}
.app-main.with-fixed-header.with-tags-view .workbench {
  height: calc(100vh - 99px);
}
</style>