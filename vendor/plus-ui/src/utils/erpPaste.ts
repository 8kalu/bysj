/**
 * 订单明细批量粘贴解析。
 *
 * 口径见 docs/需求基线.md §2 / D19：
 * - 只做「手工 + 明细批量粘贴」，不做 Excel 文件导入、不做模板；
 * - 出现错误行时整批拒绝并列出行号，不做错误行回填；
 * - 解析结果追加到当前明细，不覆盖已录入的行。
 *
 * 输入格式（从 Excel 复制的 TSV，或 CSV）：
 *   物料编码 <TAB|逗号> 数量 <TAB|逗号> 单价 [ <TAB|逗号> 期望日期 ]
 * 第一行为表头时自动跳过；空行跳过；编码大小写不敏感。
 */

export interface PasteItemOption {
  id: string | number;
  itemCode: string;
  itemName?: string;
}

export interface ParsedPasteLine {
  itemId: string | number;
  qty: number;
  price: number;
  expectDate?: string;
}

export interface PasteParseResult {
  rows: ParsedPasteLine[];
  errors: string[];
  skipped: number;
}

const HEADER_HINT = /物料|编码|数量|单价|item|code|qty|price/i;

/** 把 2026/11/10、2026-1-5 归一成 2026-11-10、2026-01-05；非法返回空串 */
function normalizeDate(raw: string): string {
  const text = raw.trim().replace(/\//g, '-');
  const m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(text);
  if (!m) return '';
  const [, y, mo, d] = m;
  const month = Number(mo);
  const day = Number(d);
  if (month < 1 || month > 12 || day < 1 || day > 31) return '';
  return `${y}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

/** 去掉千分位与货币符号，只保留数字 */
function toNumber(raw: string): number {
  const cleaned = raw.replace(/[,，\s¥$€£]/g, '');
  if (!cleaned) return Number.NaN;
  return Number(cleaned);
}

export function parsePaste(text: string, options: PasteItemOption[]): PasteParseResult {
  const rows: ParsedPasteLine[] = [];
  const errors: string[] = [];
  let skipped = 0;

  if (!text || !text.trim()) {
    return { rows, errors: ['粘贴内容为空'], skipped: 0 };
  }

  const byCode = new Map<string, PasteItemOption>();
  for (const it of options || []) {
    if (it && it.itemCode) {
      byCode.set(String(it.itemCode).trim().toLowerCase(), it);
    }
  }

  const lines = String(text).replace(/\r/g, '').split('\n');
  lines.forEach((raw, index) => {
    const lineNo = index + 1;
    if (!raw.trim()) {
      skipped += 1;
      return;
    }

    // Excel 复制出来是 TSV；也兼容逗号 / 中文逗号 / 分号分隔
    const cells = raw.includes('\t') ? raw.split('\t') : raw.split(/[,，;；]/);
    const parts = cells.map((c) => c.trim());

    if (parts.length < 3) {
      errors.push(`第 ${lineNo} 行：列数不足，需要「物料编码 / 数量 / 单价」`);
      return;
    }

    const [code, qtyRaw, priceRaw, dateRaw] = parts;

    // 表头行：首列或次列像表头就跳过
    if (HEADER_HINT.test(code) || HEADER_HINT.test(qtyRaw)) {
      skipped += 1;
      return;
    }

    const item = byCode.get(code.toLowerCase());
    if (!item) {
      errors.push(`第 ${lineNo} 行：物料编码「${code}」不存在`);
      return;
    }

    const qty = toNumber(qtyRaw);
    const price = toNumber(priceRaw);
    if (!Number.isFinite(qty) || qty <= 0) {
      errors.push(`第 ${lineNo} 行：数量「${qtyRaw}」必须是大于 0 的数字`);
      return;
    }
    if (!Number.isFinite(price) || price < 0) {
      errors.push(`第 ${lineNo} 行：单价「${priceRaw}」必须是非负数字`);
      return;
    }

    const line: ParsedPasteLine = { itemId: item.id, qty, price };
    if (dateRaw) {
      const normalized = normalizeDate(dateRaw);
      if (!normalized) {
        errors.push(`第 ${lineNo} 行：期望日期「${dateRaw}」格式应为 YYYY-MM-DD`);
        return;
      }
      line.expectDate = normalized;
    }
    rows.push(line);
  });

  // 有任一错误就整批拒绝（D19：不做错误行回填）
  if (errors.length) {
    return { rows: [], errors, skipped };
  }
  if (!rows.length) {
    return { rows, errors: ['没有解析到有效明细行'], skipped };
  }
  return { rows, errors: [], skipped };
}

/**
 * 调拨明细批量粘贴（M2-05）：每行「物料编码 / 数量」两列。
 *
 * 与 parsePaste 共用「表头跳过 / 编码大小写不敏感 / 错误整批拒绝 / 不做错误行回填」口径，
 * 只是调拨不需要单价。第 3 列起忽略，方便直接复用采购订单的三列明细区域。
 */
export interface ParsedTransferLine {
  itemId: string | number;
  qty: number;
}

export interface TransferPasteParseResult {
  rows: ParsedTransferLine[];
  errors: string[];
  skipped: number;
}

export function parseTransferPaste(text: string, options: PasteItemOption[]): TransferPasteParseResult {
  const rows: ParsedTransferLine[] = [];
  const errors: string[] = [];
  let skipped = 0;

  if (!text || !text.trim()) {
    return { rows, errors: ['粘贴内容为空'], skipped: 0 };
  }

  const byCode = new Map<string, PasteItemOption>();
  for (const it of options || []) {
    if (it && it.itemCode) {
      byCode.set(String(it.itemCode).trim().toLowerCase(), it);
    }
  }

  const lines = String(text).replace(/\r/g, '').split('\n');
  lines.forEach((raw, index) => {
    const lineNo = index + 1;
    if (!raw.trim()) {
      skipped += 1;
      return;
    }
    const cells = raw.includes('\t') ? raw.split('\t') : raw.split(/[,，;；]/);
    const parts = cells.map((c) => c.trim());
    if (parts.length < 2) {
      errors.push(`第 ${lineNo} 行：列数不足，需要「物料编码 / 数量」`);
      return;
    }
    const [code, qtyRaw] = parts;
    if (HEADER_HINT.test(code) || HEADER_HINT.test(qtyRaw)) {
      skipped += 1;
      return;
    }
    const item = byCode.get(code.toLowerCase());
    if (!item) {
      errors.push(`第 ${lineNo} 行：物料编码「${code}」不存在`);
      return;
    }
    const qty = toNumber(qtyRaw);
    if (!Number.isFinite(qty) || qty <= 0) {
      errors.push(`第 ${lineNo} 行：数量「${qtyRaw}」必须是大于 0 的数字`);
      return;
    }
    rows.push({ itemId: item.id, qty });
  });

  if (errors.length) {
    return { rows: [], errors, skipped };
  }
  if (!rows.length) {
    return { rows, errors: ['没有解析到有效明细行'], skipped };
  }
  return { rows, errors: [], skipped };
}
