export interface SupplierVO {
  /**
   * 主键
   */
  id: string | number;
  /**
   * 供应商编码
   */
  supplierCode: string;
  /**
   * 供应商名称
   */
  supplierName: string;
  /**
   * 联系人
   */
  contact: string;
  /**
   * 联系电话
   */
  phone: string;
  /**
   * 邮箱
   */
  email: string;
  address?: string;
  taxNo?: string;
  /**
   * 供应商等级（A/B/C）
   */
  level: string;
  /**
   * 账期(天)
   */
  paymentDays: number;
  /**
   * 国家代码
   */
  country: string;
  /**
   * 结算币种
   */
  currency: string;
  /**
   * 状态（0正常 1停用）
   */
  status: string;
  /**
   * 备注
   */
  remark: string;
}

export interface SupplierForm extends BaseEntity {
  /**
   * 主键
   */
  id?: string | number;
  /**
   * 供应商编码
   */
  supplierCode?: string;
  /**
   * 供应商名称
   */
  supplierName?: string;
  /**
   * 联系人
   */
  contact?: string;
  /**
   * 联系电话
   */
  phone?: string;
  /**
   * 邮箱
   */
  email?: string;
  address?: string;
  taxNo?: string;
  /**
   * 供应商等级（A/B/C）
   */
  level?: string;
  /**
   * 账期(天)
   */
  paymentDays?: number;
  /**
   * 国家代码
   */
  country?: string;
  /**
   * 结算币种
   */
  currency?: string;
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

export interface SupplierQuery extends PageQuery {
  /**
   * 供应商编码
   */
  supplierCode?: string;
  /**
   * 供应商名称
   */
  supplierName?: string;
  /**
   * 联系人
   */
  contact?: string;
  /**
   * 联系电话
   */
  phone?: string;
  /**
   * 邮箱
   */
  email?: string;
  /**
   * 供应商等级（A/B/C）
   */
  level?: string;
  /**
   * 账期(天)
   */
  paymentDays?: number;
  /**
   * 国家代码
   */
  country?: string;
  /**
   * 结算币种
   */
  currency?: string;
  /**
   * 状态（0正常 1停用）
   */
  status?: string;
  /**
   * 日期范围参数
   */
  params?: any;
}
