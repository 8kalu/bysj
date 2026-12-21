import { describe, expect, it } from 'vitest';
import { parsePaste, parseTransferPaste, type PasteItemOption } from '../erpPaste';

const ITEMS: PasteItemOption[] = [
  { id: 1000001, itemCode: 'SKU-001', itemName: '物料甲' },
  { id: 1000002, itemCode: 'SKU-002', itemName: '物料乙' },
  { id: 1000003, itemCode: 'SKU-003', itemName: '物料丙' }
];

describe('parsePaste · 正常解析', () => {
  it('Excel TSV 三行 → 三条明细', () => {
    const text = 'SKU-001\t10\t5.5\nSKU-002\t20\t3\nSKU-003\t2\t100';
    const r = parsePaste(text, ITEMS);
    expect(r.errors).toEqual([]);
    expect(r.rows).toHaveLength(3);
    expect(r.rows[0]).toEqual({ itemId: 1000001, qty: 10, price: 5.5 });
    expect(r.rows[2].price).toBe(100);
  });

  it('带表头、CRLF、空行时自动跳过', () => {
    const text = '物料编码\t数量\t单价\r\nSKU-001\t1\t2\r\n\r\nSKU-002\t3\t4\r\n';
    const r = parsePaste(text, ITEMS);
    expect(r.errors).toEqual([]);
    expect(r.rows).toHaveLength(2);
    expect(r.skipped).toBe(3); // 表头 + 2 个空行
  });

  it('兼容逗号分隔与编码大小写', () => {
    const r = parsePaste('sku-001,5,2.5\nSKU-002，6，3', ITEMS);
    expect(r.errors).toEqual([]);
    expect(r.rows).toEqual([
      { itemId: 1000001, qty: 5, price: 2.5 },
      { itemId: 1000002, qty: 6, price: 3 }
    ]);
  });

  it('千分位与货币符号可解析，日期归一为 YYYY-MM-DD', () => {
    const text = 'SKU-001\t1,000\t¥5.5\t2026/11/10';
    const r = parsePaste(text, ITEMS);
    expect(r.errors).toEqual([]);
    expect(r.rows[0]).toEqual({ itemId: 1000001, qty: 1000, price: 5.5, expectDate: '2026-11-10' });
  });

  it('单位数月份补零', () => {
    const r = parsePaste('SKU-001\t1\t2\t2026-1-5', ITEMS);
    expect(r.rows[0].expectDate).toBe('2026-01-05');
  });
});

describe('parsePaste · 整批拒绝（不做错误行回填）', () => {
  it('未知物料编码 → 返回 0 行并指出行号', () => {
    const r = parsePaste('SKU-001\t1\t2\nNOPE\t3\t4', ITEMS);
    expect(r.rows).toHaveLength(0);
    expect(r.errors).toHaveLength(1);
    expect(r.errors[0]).toContain('第 2 行');
  });

  it('数量 <= 0 或非数字被拒绝', () => {
    const r = parsePaste('SKU-001\t0\t2\nSKU-002\tabc\t3', ITEMS);
    expect(r.rows).toHaveLength(0);
    expect(r.errors).toHaveLength(2);
  });

  it('单价为负被拒绝', () => {
    const r = parsePaste('SKU-001\t1\t-2', ITEMS);
    expect(r.errors[0]).toContain('单价');
  });

  it('列数不足被拒绝', () => {
    const r = parsePaste('SKU-001\t1', ITEMS);
    expect(r.errors[0]).toContain('列数不足');
  });

  it('非法日期被拒绝', () => {
    const r = parsePaste('SKU-001\t1\t2\t下周三', ITEMS);
    expect(r.errors[0]).toContain('期望日期');
  });

  it('空内容被拒绝', () => {
    expect(parsePaste('   ', ITEMS).errors[0]).toContain('为空');
  });
});

// M2-05 调拨：两列（编码 / 数量），与订单粘贴共用错误整批拒绝口径
describe('parseTransferPaste · 调拨两列解析', () => {
  it('两行 TSV → 两条调拨明细，不带单价', () => {
    const r = parseTransferPaste('SKU-001\t10\nSKU-002\t20', ITEMS);
    expect(r.errors).toEqual([]);
    expect(r.rows).toEqual([
      { itemId: 1000001, qty: 10 },
      { itemId: 1000002, qty: 20 }
    ]);
  });

  it('表头、空行、逗号分隔与编码大小写', () => {
    const r = parseTransferPaste('物料编码\t数量\r\nsku-001,5\r\n\r\nSKU-002，6\r\n', ITEMS);
    expect(r.errors).toEqual([]);
    expect(r.rows).toHaveLength(2);
    expect(r.skipped).toBe(3);
  });

  it('三列（含单价）可复用，多余列忽略；千分位与货币符号可解析', () => {
    const r = parseTransferPaste('SKU-001\t1,000\t¥5.5\nSKU-002\t2\t3', ITEMS);
    expect(r.errors).toEqual([]);
    expect(r.rows[0]).toEqual({ itemId: 1000001, qty: 1000 });
    expect(r.rows[1].qty).toBe(2);
  });

  it('未知编码 / 数量 <= 0 整批拒绝并指出行号', () => {
    const r = parseTransferPaste('SKU-001\t1\nNOPE\t3\nSKU-002\t-2', ITEMS);
    expect(r.rows).toHaveLength(0);
    expect(r.errors).toHaveLength(2);
    expect(r.errors[0]).toContain('第 2 行');
  });

  it('列数不足与空内容被拒绝', () => {
    expect(parseTransferPaste('SKU-001', ITEMS).errors[0]).toContain('列数不足');
    expect(parseTransferPaste('  ', ITEMS).errors[0]).toContain('为空');
  });
});
