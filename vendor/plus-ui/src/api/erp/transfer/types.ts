/** 库存调拨（M2-05）接口类型。口径见 docs/sdd/specs/M2-05-库存调拨/spec.md */

export interface TransferQuery {
  pageNum: number;
  pageSize: number;
  transferNo?: string;
  fromWarehouseId?: number | string;
  toWarehouseId?: number | string;
  status?: string;
}

export interface TransferVO {
  id?: number | string;
  transferNo?: string;
  fromWarehouseId?: number | string;
  toWarehouseId?: number | string;
  transferDate?: string;
  status?: string;
  operatorId?: number | string;
  postTime?: string;
  reverseTime?: string;
  reverseReason?: string;
  reverseType?: string;
  remark?: string;
  createTime?: string;
}

export interface TransferItemVO {
  id?: number | string;
  transferId?: number | string;
  itemId?: number | string;
  qty?: number | string;
  remark?: string;
}

/** 建单入参：草稿，不动库存 */
export interface TransferSaveBo {
  fromWarehouseId: number | string;
  toWarehouseId: number | string;
  transferDate: string;
  remark?: string;
  items: Array<{
    itemId: number | string;
    qty: number;
    remark?: string;
  }>;
}
