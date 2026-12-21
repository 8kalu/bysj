export interface CustomerVO {
  /**
   * 主键
   */
  id: string | number;
  /**
   * 客户编码
   */
  customerCode: string;
  /**
   * 客户名称
   */
  customerName: string;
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
   * 国家代码
   */
  country: string;
  /**
   * 结算币种
   */
  currency: string;
  /**
   * 来源平台（AMZ/SHOPEE/TIKTOK/WEB）
   */
  platform: string;
  /**
   * 平台店铺账号
   */
  platformAccount: string;
  /**
   * 账期(天)
   */
  creditDays: number;
  /**
   * 等级（A/B/C）
   */
  level: string;
  /**
   * 状态（0正常 1停用）
   */
  status: string;
  /**
   * 备注
   */
  remark: string;
}

export interface CustomerForm extends BaseEntity {
  /**
   * 主键
   */
  id?: string | number;
  /**
   * 客户编码
   */
  customerCode?: string;
  /**
   * 客户名称
   */
  customerName?: string;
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
   * 国家代码
   */
  country?: string;
  /**
   * 结算币种
   */
  currency?: string;
  /**
   * 来源平台（AMZ/SHOPEE/TIKTOK/WEB）
   */
  platform?: string;
  /**
   * 平台店铺账号
   */
  platformAccount?: string;
  /**
   * 账期(天)
   */
  creditDays?: number;
  /**
   * 等级（A/B/C）
   */
  level?: string;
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

export interface CustomerQuery extends PageQuery {
  /**
   * 客户编码
   */
  customerCode?: string;
  /**
   * 客户名称
   */
  customerName?: string;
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
   * 国家代码
   */
  country?: string;
  /**
   * 结算币种
   */
  currency?: string;
  /**
   * 来源平台（AMZ/SHOPEE/TIKTOK/WEB）
   */
  platform?: string;
  /**
   * 平台店铺账号
   */
  platformAccount?: string;
  /**
   * 账期(天)
   */
  creditDays?: number;
  /**
   * 等级（A/B/C）
   */
  level?: string;
  /**
   * 状态（0正常 1停用）
   */
  status?: string;
  /**
   * 日期范围参数
   */
  params?: any;
}
