<template>
  <div class="p-2 page-shell erp-stockBalance-page">
    <div class="search-wrap">
      <el-card shadow="hover" class="search-panel" :class="{ 'is-collapsed': !showSearch }">
        <template #header>
          <div class="panel-heading search-panel-toggle" @click.stop="showSearch = !showSearch">
            <div><h3>筛选条件</h3></div>
          </div>
        </template>
        <el-form ref="queryFormRef" :model="queryParams" :inline="true" class="query-form">
            <el-form-item label="物料ID" prop="itemId">
              <el-input-number v-model="queryParams.itemId" controls-position="right" />
            </el-form-item>
            <el-form-item label="仓库ID" prop="warehouseId">
              <el-input-number v-model="queryParams.warehouseId" controls-position="right" />
            </el-form-item>
            <el-form-item label="批次号" prop="batchNo">
              <el-input v-model="queryParams.batchNo" placeholder="请输入批次号" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="现有数量" prop="qty">
              <el-input-number v-model="queryParams.qty" controls-position="right" />
            </el-form-item>
            <el-form-item label="锁定数量" prop="lockedQty">
              <el-input-number v-model="queryParams.lockedQty" controls-position="right" />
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
            <h3>库存余额列表</h3>
          </div>
          <div class="toolbar-actions">
            <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['erp:stockBalance:add']">新增</el-button>
            <el-button type="success" plain icon="Edit" :disabled="single" @click="handleUpdate()" v-hasPermi="['erp:stockBalance:edit']">修改</el-button>
            <el-button type="danger" plain icon="Delete" :disabled="multiple" @click="handleDelete()" v-hasPermi="['erp:stockBalance:remove']">删除</el-button>
            <el-button type="warning" plain icon="Download" @click="handleExport" v-hasPermi="['erp:stockBalance:export']">导出</el-button>
            <right-toolbar v-model:show-search="showSearch" :search="false" @query-table="getList"></right-toolbar>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" border class="data-table" :data="stockBalanceList" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="55" align="center" />
        <el-table-column label="主键" align="center" prop="id" />
        <el-table-column label="物料ID" align="center" prop="itemId" />
        <el-table-column label="仓库ID" align="center" prop="warehouseId" />
        <el-table-column label="批次号" align="center" prop="batchNo" />
        <el-table-column label="现有数量" align="center" prop="qty" />
        <el-table-column label="锁定数量" align="center" prop="lockedQty" />
        <el-table-column label="操作" align="center" class-name="small-padding fixed-width">
          <template #default="scope">
            <el-tooltip content="修改" placement="top">
              <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['erp:stockBalance:edit']"></el-button>
            </el-tooltip>
            <el-tooltip content="删除" placement="top">
              <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['erp:stockBalance:remove']"></el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>

      <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />
    </el-card>
    <!-- 添加或修改库存余额对话框 -->
    <el-dialog :title="dialog.title" v-model="dialog.visible" width="500px" append-to-body>
      <el-form ref="stockBalanceFormRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="物料ID" prop="itemId">
          <el-input-number v-model="form.itemId" controls-position="right" />
        </el-form-item>
        <el-form-item label="仓库ID" prop="warehouseId">
          <el-input-number v-model="form.warehouseId" controls-position="right" />
        </el-form-item>
        <el-form-item label="批次号" prop="batchNo">
          <el-input v-model="form.batchNo" placeholder="请输入批次号" />
        </el-form-item>
        <el-form-item label="现有数量" prop="qty">
          <el-input-number v-model="form.qty" controls-position="right" />
        </el-form-item>
        <el-form-item label="锁定数量" prop="lockedQty">
          <el-input-number v-model="form.lockedQty" controls-position="right" />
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

<script setup name="StockBalance" lang="ts">
import {
  addStockBalance,
  delStockBalance,
  getStockBalance,
  listStockBalance,
  updateStockBalance
} from '@/api/erp/stockBalance';
import { StockBalanceForm, StockBalanceQuery, StockBalanceVO } from '@/api/erp/stockBalance/types';
import { useLoading } from '@/hooks/async/useLoading';
import { useFormDialog } from '@/hooks/dialog/useFormDialog';
import { useSearchReset } from '@/hooks/form/useSearchReset';
import { useSearchToggle } from '@/hooks/form/useSearchToggle';
import { useTableSelection } from '@/hooks/table/useTableSelection';
import modal from '@/plugins/modal';
import { download as requestDownload } from '@/utils/request';



const stockBalanceList = ref<StockBalanceVO[]>([]);
const buttonLoading = ref(false);
const { loading, withLoading } = useLoading(true);
const { showSearch } = useSearchToggle();
const total = ref(0);

const queryFormRef = ref<ElFormInstance>();
const stockBalanceFormRef = ref<ElFormInstance>();

const initFormData: StockBalanceForm = {
  id: undefined,
  itemId: undefined,
  warehouseId: undefined,
  batchNo: undefined,
  qty: undefined,
  lockedQty: undefined,
  createDept: undefined,
  createBy: undefined,
  createTime: undefined,
  updateBy: undefined,
  updateTime: undefined,
}
const data = reactive<PageData<StockBalanceForm, StockBalanceQuery>>({
  form: { ...initFormData },
  queryParams: {
    pageNum: 1,
    pageSize: 10,
    itemId: undefined,
    warehouseId: undefined,
    batchNo: undefined,
    qty: undefined,
    lockedQty: undefined,
    params: {
    }
  },
  rules: {
id: [
      { required: true, message: "主键不能为空", trigger: "change" }
    ],
itemId: [
      { required: true, message: "物料ID不能为空", trigger: "change" }
    ],
warehouseId: [
      { required: true, message: "仓库ID不能为空", trigger: "change" }
    ],
batchNo: [
      { required: true, message: "批次号不能为空", trigger: "blur" }
    ],
qty: [
      { required: true, message: "现有数量不能为空", trigger: "change" }
    ],
lockedQty: [
      { required: true, message: "锁定数量不能为空", trigger: "change" }
    ],
  }
});

const { queryParams, form, rules } = toRefs(data);
const { ids, single, multiple, handleSelectionChange } = useTableSelection<StockBalanceVO>(item => item.id);
const { dialog, resetForm: reset, openDialog, showDialog, closeDialog } = useFormDialog({
  form,
  formRef: stockBalanceFormRef,
  initialFormData: initFormData
});

/** 查询库存余额列表 */
const getList = async () => {
  await withLoading(async () => {
    const res = await listStockBalance(queryParams.value);
    stockBalanceList.value = res.data?.rows;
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
  openDialog('添加库存余额');
};

/** 修改按钮操作 */
const handleUpdate = async (row?: Partial<StockBalanceVO>) => {
  reset();
  const _id = row?.id || ids.value[0];
  const res = await getStockBalance(_id);
  Object.assign(form.value, res.data);
  showDialog('修改库存余额');
};

/** 提交按钮 */
const submitForm = () => {
  stockBalanceFormRef.value?.validate(async (valid: boolean) => {
    if (valid) {
      buttonLoading.value = true;
      if (form.value.id) {
        await updateStockBalance(form.value).finally(() => (buttonLoading.value = false));
      } else {
        await addStockBalance(form.value).finally(() => (buttonLoading.value = false));
      }
      modal.msgSuccess('操作成功');
      closeDialog();
      await getList();
    }
  });
};

/** 删除按钮操作 */
const handleDelete = async (row?: Partial<StockBalanceVO>) => {
  const _ids = row?.id || ids.value;
  await modal.confirm('是否确认删除库存余额编号为"' + _ids + '"的数据项？');
  await delStockBalance(_ids);
  modal.msgSuccess('删除成功');
  await getList();
};

/** 导出按钮操作 */
const handleExport = () => {
  requestDownload(
    'erp/stockBalance/export',
    {
      ...queryParams.value
    },
    `stockBalance_${new Date().getTime()}.xlsx`
  );
};



onMounted(() => {
  getList();
});
</script>

