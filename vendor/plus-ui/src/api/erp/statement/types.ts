/**
 * 供应商对账单（M2-01）类型
 */
export interface StatementQuery {
  /** yyyy-MM */
  month: string;
  supplierId?: number | string;
}

export interface StatementLine {
  receiptId: number | string;
  receiptNo: string;
  receiptDate: string;
  status: string;
  statusText: string;
  reverseType?: string;
  reverseTime?: string;
  orderId: number | string;
  orderNo: string;
  supplierId: number | string;
  supplierName: string;
  currency: string;
  exchangeRate: number;
  /** 原币金额，已红冲为负 */
  amount: number;
  /** 本位币金额，已红冲为负 */
  amountBase: number;
  lineCount: number;
}

export interface SupplierTotal {
  supplierId: number | string;
  supplierName: string;
  totalBase: number;
  docs: number;
}

export interface CurrencyTotal {
  currency: string;
  totalAmount: number;
  totalBase: number;
  docs: number;
}

export interface SupplierStatementVo {
  month: string;
  supplierId?: number | string;
  lines: StatementLine[];
  bySupplier: SupplierTotal[];
  byCurrency: CurrencyTotal[];
  totalBase: number;
  totalDocs: number;
  totalLines: number;
}
