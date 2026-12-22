export type ErpId = string | number;

export interface Citation {
  chunkId: ErpId;
  docTitle: string;
  clauseNo: string;
  title: string;
  snippet: string;
  clausePath?: string;
  page?: number;
}

export interface DraftLine {
  itemId: ErpId;
  itemCode: string;
  itemName: string;
  qty: number;
  price: number;
  amount: number;
  expectDate?: string;
}

export interface DraftPreview {
  supplierName: string;
  currency: string;
  exchangeRate: number | string;
  totalAmount: number | string;
  amountBase: number | string;
  orderDate: string;
  expectDate?: string;
  expiresAt: number;
  items: DraftLine[];
}

export interface Confirmation {
  orderId: ErpId;
  orderNo: string;
  exchangeRate: number;
  amountBase: number | string;
  confirmedAt: string;
}

interface TextBlock {
  title: string;
  type: 'text';
  text: string;
}

interface CitationListBlock {
  title: string;
  type: 'citation_list' | 'candidate_list';
  items: Citation[];
}

interface CitationBlock {
  title: string;
  type: 'citation';
  chunkId: ErpId;
  docTitle: string;
  clauseNo: string;
  text: string;
}

interface TableBlock {
  title: string;
  type: 'table';
  columns: string[];
  rows: Record<string, string | number>[];
}

interface MetricsBlock {
  title: string;
  type: 'kpi';
  items: { label: string; value: string | number }[];
}

export interface DraftBlock {
  title: string;
  type: 'draft';
  confirmToken: string;
  expiresAt: number;
  summary: Omit<DraftPreview, 'items' | 'expiresAt'>;
  items: DraftLine[];
}

export type Block = TextBlock | CitationListBlock | CitationBlock | TableBlock | MetricsBlock | DraftBlock;

export interface Artifact {
  id: number;
  block: Block;
  open: boolean;
  confirmation?: Confirmation;
}

export interface Step {
  name: string;
  status: string;
  ms?: number;
}

export interface Message {
  role: 'user' | 'assistant';
  content: string;
  status?: 'running' | 'failed' | 'cancelled';
  auditId?: ErpId;
  steps?: Step[];
}

export type StreamEvent =
  | { type: 'meta'; runId: string; sessionId: string }
  | { type: 'step_start'; tool: string }
  | { type: 'step_end'; tool: string; status: string; ms: number }
  | { type: 'block'; block: Block }
  | { type: 'done'; reply: string; blocks: Block[]; auditId: ErpId; trace: { mock: boolean; modelUsed?: boolean } }
  | { type: 'error' | 'cancelled'; message: string };

export interface AuditRow {
  id: string;
  event: 'chat' | 'cancelled' | 'confirmed';
  question: string;
  tool_name?: string;
  hit_docs?: string;
  order_no?: string;
  exchange_rate?: string | number;
  user_id: string;
  create_time: string;
}

export interface ClauseRecord {
  id: ErpId;
  doc_title: string;
  doc_code: string;
  clause_no: string;
  clause_path: string;
  content: string;
  page_no?: number;
}

export function money(value: string | number, currency = 'CNY') {
  const amount = Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
  return currency === 'CNY' ? `¥${amount}` : `${currency} ${amount}`;
}
