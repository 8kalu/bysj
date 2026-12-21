export interface ItemVO {
  /**
   * 主键
   */
  id: string | number;
  /**
   * 物料编码
   */
  itemCode: string;
  /**
   * 物料名称
   */
  itemName: string;
  /**
   * 规格型号
   */
  spec: string;
  /**
   * 计量单位
   */
  unit: string;
  /**
   * 物料类别
   */
  category: string;
  /**
   * 安全库存
   */
  safetyStock: number;
  /**
   * 标准单价
   */
  standardPrice: number;
  /**
   * 海关HS编码
   */
  hsCode: string;
  /**
   * 原产国代码
   */
  originCountry: string;
  /**
   * 单件毛重(kg)
   */
  weight: number;
  /**
   * 单件体积(m3)
   */
  volume: number;
  /**
   * 状态（0正常 1停用）
   */
  status: string;
  /**
   * 备注
   */
  remark: string;
}

export interface ItemForm extends BaseEntity {
  /**
   * 主键
   */
  id?: string | number;
  /**
   * 物料编码
   */
  itemCode?: string;
  /**
   * 物料名称
   */
  itemName?: string;
  /**
   * 规格型号
   */
  spec?: string;
  /**
   * 计量单位
   */
  unit?: string;
  /**
   * 物料类别
   */
  category?: string;
  /**
   * 安全库存
   */
  safetyStock?: number;
  /**
   * 标准单价
   */
  standardPrice?: number;
  /**
   * 海关HS编码
   */
  hsCode?: string;
  /**
   * 原产国代码
   */
  originCountry?: string;
  /**
   * 单件毛重(kg)
   */
  weight?: number;
  /**
   * 单件体积(m3)
   */
  volume?: number;
  /**
   * 状态（0正常 1停用）
   */
  status?: string;
  /**
   * 创建部门
   */
  createDept?: number;
  /**
   * 创建者
   */
  createBy?: number;
  /**
   * 创建时间
   */
  createTime?: string;
  /**
   * 更新者
   */
  updateBy?: number;
  /**
   * 更新时间
   */
  updateTime?: string;
  /**
   * 备注
   */
  remark?: string;
}

export interface ItemQuery extends PageQuery {
  /**
   * 物料编码
   */
  itemCode?: string;
  /**
   * 物料名称
   */
  itemName?: string;
  /**
   * 规格型号
   */
  spec?: string;
  /**
   * 计量单位
   */
  unit?: string;
  /**
   * 物料类别
   */
  category?: string;
  /**
   * 安全库存
   */
  safetyStock?: number;
  /**
   * 标准单价
   */
  standardPrice?: number;
  /**
   * 海关HS编码
   */
  hsCode?: string;
  /**
   * 原产国代码
   */
  originCountry?: string;
  /**
   * 单件毛重(kg)
   */
  weight?: number;
  /**
   * 单件体积(m3)
   */
  volume?: number;
  /**
   * 状态（0正常 1停用）
   */
  status?: string;
  /**
   * 日期范围参数
   */
  params?: any;
}
