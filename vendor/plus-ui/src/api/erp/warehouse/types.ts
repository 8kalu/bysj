export interface WarehouseVO {
  /**
   * 主键
   */
  id: string | number;
  /**
   * 仓库编码
   */
  warehouseCode: string;
  /**
   * 仓库名称
   */
  warehouseName: string;
  /**
   * 仓库类型（1国内仓 2海外仓 3在途仓）
   */
  warehouseType: string;
  /**
   * 所在国家代码
   */
  country: string;
  /**
   * 地址
   */
  address: string;
  /**
   * 状态（0正常 1停用）
   */
  status: string;
  /**
   * 备注
   */
  remark: string;
}

export interface WarehouseForm extends BaseEntity {
  /**
   * 主键
   */
  id?: string | number;
  /**
   * 仓库编码
   */
  warehouseCode?: string;
  /**
   * 仓库名称
   */
  warehouseName?: string;
  /**
   * 仓库类型（1国内仓 2海外仓 3在途仓）
   */
  warehouseType?: string;
  /**
   * 所在国家代码
   */
  country?: string;
  /**
   * 地址
   */
  address?: string;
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

export interface WarehouseQuery extends PageQuery {
  /**
   * 仓库编码
   */
  warehouseCode?: string;
  /**
   * 仓库名称
   */
  warehouseName?: string;
  /**
   * 仓库类型（1国内仓 2海外仓 3在途仓）
   */
  warehouseType?: string;
  /**
   * 所在国家代码
   */
  country?: string;
  /**
   * 地址
   */
  address?: string;
  /**
   * 状态（0正常 1停用）
   */
  status?: string;
  /**
   * 日期范围参数
   */
  params?: any;
}
