<template>
  <div class="erp-page p-2 page-shell erp-customer-page">
    <ErpPageHeader title="客户主数据" />
    <div class="search-wrap">
      <el-card shadow="hover" class="search-panel" :class="{ 'is-collapsed': !showSearch }">
        <template #header>
          <div class="panel-heading search-panel-toggle" @click.stop="showSearch = !showSearch">
            <div><h3>筛选条件</h3></div>
          </div>
        </template>
        <el-form ref="queryFormRef" :model="queryParams" :inline="true" class="query-form">
            <el-form-item label="客户编码" prop="customerCode">
              <el-input v-model="queryParams.customerCode" placeholder="请输入客户编码" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="客户名称" prop="customerName">
              <el-input v-model="queryParams.customerName" placeholder="请输入客户名称" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="联系人" prop="contact">
              <el-input v-model="queryParams.contact" placeholder="请输入联系人" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="联系电话" prop="phone">
              <el-input v-model="queryParams.phone" placeholder="请输入联系电话" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="邮箱" prop="email">
              <el-input v-model="queryParams.email" placeholder="请输入邮箱" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="国家代码" prop="country">
              <el-input v-model="queryParams.country" placeholder="请输入国家代码" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="结算币种" prop="currency">
              <el-input v-model="queryParams.currency" placeholder="请输入结算币种" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="来源平台" prop="platform">
              <el-input v-model="queryParams.platform" placeholder="请输入来源平台" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="平台店铺账号" prop="platformAccount">
              <el-input v-model="queryParams.platformAccount" placeholder="请输入平台店铺账号" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="账期(天)" prop="creditDays">
              <el-input-number v-model="queryParams.creditDays" controls-position="right" />
            </el-form-item>
            <el-form-item label="等级" prop="level">
              <el-input v-model="queryParams.level" placeholder="请输入等级" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="状态" prop="status">
              <el-select v-model="queryParams.status" placeholder="请选择状态" clearable >
                <el-option label="请选择字典生成" value="" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
              <el-button icon="Refresh" @click="resetQuery">重置</el-button>
            </el-form-item>
        </el-form>
      </el-card>
    </div>

    <el-card shadow="hover" class="table-panel">
      <template #header>
        <div class="toolbar-shell">
          <div class="table-heading">
            <h3>客户主数据列表</h3>
          </div>
          <div class="toolbar-actions">
            <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['erp:customer:add']">新增</el-button>
            <el-button type="success" plain icon="Edit" :disabled="single" @click="handleUpdate()" v-hasPermi="['erp:customer:edit']">修改</el-button>
            <el-button type="danger" plain icon="Delete" :disabled="multiple" @click="handleDelete()" v-hasPermi="['erp:customer:remove']">删除</el-button>
            <el-button type="warning" plain icon="Download" @click="handleExport" v-hasPermi="['erp:customer:export']">导出</el-button>
            <right-toolbar v-model:show-search="showSearch" :search="false" @query-table="getList"></right-toolbar>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" border class="data-table" :data="customerList" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="55" align="center" />
        <el-table-column label="主键" align="center" prop="id" />
        <el-table-column label="客户编码" align="center" prop="customerCode" />
        <el-table-column label="客户名称" align="center" prop="customerName" />
        <el-table-column label="联系人" align="center" prop="contact" />
        <el-table-column label="联系电话" align="center" prop="phone" />
        <el-table-column label="邮箱" align="center" prop="email" />
        <el-table-column label="国家代码" align="center" prop="country" />
        <el-table-column label="结算币种" align="center" prop="currency" />
        <el-table-column label="来源平台" align="center" prop="platform" />
        <el-table-column label="平台店铺账号" align="center" prop="platformAccount" />
        <el-table-column label="账期(天)" align="center" prop="creditDays" />
        <el-table-column label="等级" align="center" prop="level" />
        <el-table-column label="状态" align="center" prop="status" />
        <el-table-column label="备注" align="center" prop="remark" />
        <el-table-column label="操作" align="center" class-name="small-padding fixed-width">
          <template #default="scope">
            <el-tooltip content="修改" placement="top">
              <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['erp:customer:edit']"></el-button>
            </el-tooltip>
            <el-tooltip content="删除" placement="top">
              <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['erp:customer:remove']"></el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>

      <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />
    </el-card>
    <!-- 添加或修改客户主数据对话框 -->
    <el-dialog :title="dialog.title" v-model="dialog.visible" width="500px" append-to-body>
      <el-form ref="customerFormRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="客户编码" prop="customerCode">
          <el-input v-model="form.customerCode" placeholder="请输入客户编码" />
        </el-form-item>
        <el-form-item label="客户名称" prop="customerName">
          <el-input v-model="form.customerName" placeholder="请输入客户名称" />
        </el-form-item>
        <el-form-item label="联系人" prop="contact">
          <el-input v-model="form.contact" placeholder="请输入联系人" />
        </el-form-item>
        <el-form-item label="联系电话" prop="phone">
          <el-input v-model="form.phone" placeholder="请输入联系电话" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="请输入邮箱" />
        </el-form-item>
          <el-form-item label="收货地址" prop="address">
            <el-input v-model="form.address" placeholder="Street / City / Country" />
          </el-form-item>
          <el-form-item label="税号/VAT" prop="taxNo">
            <el-input v-model="form.taxNo" placeholder="VAT / EORI / 税号" />
          </el-form-item>
        <el-form-item label="国家代码" prop="country">
          <el-input v-model="form.country" placeholder="请输入国家代码" />
        </el-form-item>
        <el-form-item label="结算币种" prop="currency">
          <el-input v-model="form.currency" placeholder="请输入结算币种" />
        </el-form-item>
        <el-form-item label="来源平台" prop="platform">
          <el-input v-model="form.platform" placeholder="请输入来源平台" />
        </el-form-item>
        <el-form-item label="平台店铺账号" prop="platformAccount">
          <el-input v-model="form.platformAccount" placeholder="请输入平台店铺账号" />
        </el-form-item>
        <el-form-item label="账期(天)" prop="creditDays">
          <el-input-number v-model="form.creditDays" controls-position="right" />
        </el-form-item>
        <el-form-item label="等级" prop="level">
          <el-input v-model="form.level" placeholder="请输入等级" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="form.status">
            <el-radio value="1">请选择字典生成</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="创建部门" prop="createDept">
          <el-input-number v-model="form.createDept" controls-position="right" />
        </el-form-item>
        <el-form-item label="创建者" prop="createBy">
          <el-input-number v-model="form.createBy" controls-position="right" />
        </el-form-item>
        <el-form-item label="创建时间" prop="createTime">
          <el-date-picker clearable
            v-model="form.createTime"
            type="datetime"
            value-format="YYYY-MM-DD HH:mm:ss"
            placeholder="请选择创建时间">
          </el-date-picker>
        </el-form-item>
        <el-form-item label="更新者" prop="updateBy">
          <el-input-number v-model="form.updateBy" controls-position="right" />
        </el-form-item>
        <el-form-item label="更新时间" prop="updateTime">
          <el-date-picker clearable
            v-model="form.updateTime"
            type="datetime"
            value-format="YYYY-MM-DD HH:mm:ss"
            placeholder="请选择更新时间">
          </el-date-picker>
        </el-form-item>
        <el-form-item label="备注" prop="remark">
            <el-input v-model="form.remark" type="textarea" placeholder="请输入内容" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button :loading="buttonLoading" type="primary" @click="submitForm">确 定</el-button>
          <el-button @click="cancel">取 消</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="Customer" lang="ts">
import {
  addCustomer,
  delCustomer,
  getCustomer,
  listCustomer,
  updateCustomer
} from '@/api/erp/customer';
import { CustomerForm, CustomerQuery, CustomerVO } from '@/api/erp/customer/types';
import { useLoading } from '@/hooks/async/useLoading';
import { useFormDialog } from '@/hooks/dialog/useFormDialog';
import { useSearchReset } from '@/hooks/form/useSearchReset';
import { useSearchToggle } from '@/hooks/form/useSearchToggle';
import { useTableSelection } from '@/hooks/table/useTableSelection';
import modal from '@/plugins/modal';
import { download as requestDownload } from '@/utils/request';



const customerList = ref<CustomerVO[]>([]);
const buttonLoading = ref(false);
const { loading, withLoading } = useLoading(true);
const { showSearch } = useSearchToggle();
const total = ref(0);

const queryFormRef = ref<ElFormInstance>();
const customerFormRef = ref<ElFormInstance>();

const initFormData: CustomerForm = {
  id: undefined,
  customerCode: undefined,
  customerName: undefined,
  contact: undefined,
  phone: undefined,
  email: undefined,
  country: undefined,
  currency: undefined,
  platform: undefined,
  platformAccount: undefined,
  creditDays: undefined,
  level: undefined,
  status: undefined,
  createDept: undefined,
  createBy: undefined,
  createTime: undefined,
  updateBy: undefined,
  updateTime: undefined,
  remark: undefined,
}
const data = reactive<PageData<CustomerForm, CustomerQuery>>({
  form: { ...initFormData },
  queryParams: {
    pageNum: 1,
    pageSize: 10,
    customerCode: undefined,
    customerName: undefined,
    contact: undefined,
    phone: undefined,
    email: undefined,
    country: undefined,
    currency: undefined,
    platform: undefined,
    platformAccount: undefined,
    creditDays: undefined,
    level: undefined,
    status: undefined,
    params: {
    }
  },
  rules: {
id: [
      { required: true, message: "主键不能为空", trigger: "change" }
    ],
customerCode: [
      { required: true, message: "客户编码不能为空", trigger: "blur" }
    ],
customerName: [
      { required: true, message: "客户名称不能为空", trigger: "blur" }
    ],
  }
});

const { queryParams, form, rules } = toRefs(data);
const { ids, single, multiple, handleSelectionChange } = useTableSelection<CustomerVO>(item => item.id);
const { dialog, resetForm: reset, openDialog, showDialog, closeDialog } = useFormDialog({
  form,
  formRef: customerFormRef,
  initialFormData: initFormData
});

/** 查询客户主数据列表 */
const getList = async () => {
  await withLoading(async () => {
    const res = await listCustomer(queryParams.value);
    customerList.value = res.data?.rows;
    total.value = res.data?.total;
  });
};

/** 取消按钮 */
const cancel = () => {
  reset();
  closeDialog();
};

/** 搜索按钮操作 */
const handleQuery = () => {
  queryParams.value.pageNum = 1;
  getList();
};

const { resetQuery } = useSearchReset({
  queryFormRef,
  queryParams,
  pageNumKey: 'pageNum',
  pageSizeKey: 'pageSize',
  initialPageSize: 10,
  resetExtras: () => {
  },
  afterReset: () => {
    handleQuery();
  }
});

/** 新增按钮操作 */
const handleAdd = () => {
  openDialog('添加客户主数据');
};

/** 修改按钮操作 */
const handleUpdate = async (row?: Partial<CustomerVO>) => {
  reset();
  const selectedId = row?.id || ids.value[0];
  const res = await getCustomer(selectedId);
  Object.assign(form.value, res.data);
  showDialog('修改客户主数据');
};

/** 提交按钮 */
const submitForm = () => {
  customerFormRef.value?.validate(async (valid: boolean) => {
    if (valid) {
      buttonLoading.value = true;
      if (form.value.id) {
        await updateCustomer(form.value).finally(() => (buttonLoading.value = false));
      } else {
        await addCustomer(form.value).finally(() => (buttonLoading.value = false));
      }
      modal.msgSuccess('操作成功');
      closeDialog();
      await getList();
    }
  });
};

/** 删除按钮操作 */
const handleDelete = async (row?: Partial<CustomerVO>) => {
  const selectedIds = row?.id || ids.value;
  await modal.confirm('是否确认删除客户主数据编号为"' + selectedIds + '"的数据项？');
  await delCustomer(selectedIds);
  modal.msgSuccess('删除成功');
  await getList();
};

/** 导出按钮操作 */
const handleExport = () => {
  requestDownload(
    'erp/customer/export',
    {
      ...queryParams.value
    },
    `customer_${new Date().getTime()}.xlsx`
  );
};



onMounted(() => {
  getList();
});
</script>

