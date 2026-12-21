<template>
  <div class="erp-page p-2 page-shell erp-item-page">
    <ErpPageHeader title="物料主数据" />
    <div class="search-wrap">
      <el-card shadow="hover" class="search-panel" :class="{ 'is-collapsed': !showSearch }">
        <template #header>
          <div class="panel-heading search-panel-toggle" @click.stop="showSearch = !showSearch">
            <div><h3>筛选条件</h3></div>
          </div>
        </template>
        <el-form ref="queryFormRef" :model="queryParams" :inline="true" class="query-form">
            <el-form-item label="物料编码" prop="itemCode">
              <el-input v-model="queryParams.itemCode" placeholder="请输入物料编码" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="物料名称" prop="itemName">
              <el-input v-model="queryParams.itemName" placeholder="请输入物料名称" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="规格型号" prop="spec">
              <el-input v-model="queryParams.spec" placeholder="请输入规格型号" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="计量单位" prop="unit">
              <el-input v-model="queryParams.unit" placeholder="请输入计量单位" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="物料类别" prop="category">
              <el-input v-model="queryParams.category" placeholder="请输入物料类别" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="安全库存" prop="safetyStock">
              <el-input-number v-model="queryParams.safetyStock" controls-position="right" />
            </el-form-item>
            <el-form-item label="标准单价" prop="standardPrice">
              <el-input-number v-model="queryParams.standardPrice" controls-position="right" />
            </el-form-item>
            <el-form-item label="海关HS编码" prop="hsCode">
              <el-input v-model="queryParams.hsCode" placeholder="请输入海关HS编码" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="原产国代码" prop="originCountry">
              <el-input v-model="queryParams.originCountry" placeholder="请输入原产国代码" clearable @keyup.enter="handleQuery" />
            </el-form-item>
            <el-form-item label="单件毛重(kg)" prop="weight">
              <el-input-number v-model="queryParams.weight" controls-position="right" />
            </el-form-item>
            <el-form-item label="单件体积(m3)" prop="volume">
              <el-input-number v-model="queryParams.volume" controls-position="right" />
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
            <h3>物料主数据列表</h3>
          </div>
          <div class="toolbar-actions">
            <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['erp:item:add']">新增</el-button>
            <el-button type="success" plain icon="Edit" :disabled="single" @click="handleUpdate()" v-hasPermi="['erp:item:edit']">修改</el-button>
            <el-button type="danger" plain icon="Delete" :disabled="multiple" @click="handleDelete()" v-hasPermi="['erp:item:remove']">删除</el-button>
            <el-button type="warning" plain icon="Download" @click="handleExport" v-hasPermi="['erp:item:export']">导出</el-button>
            <right-toolbar v-model:show-search="showSearch" :search="false" @query-table="getList"></right-toolbar>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" border class="data-table" :data="itemList" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="55" align="center" />
        <el-table-column label="主键" align="center" prop="id" />
        <el-table-column label="物料编码" align="center" prop="itemCode" />
        <el-table-column label="物料名称" align="center" prop="itemName" />
        <el-table-column label="规格型号" align="center" prop="spec" />
        <el-table-column label="计量单位" align="center" prop="unit" />
        <el-table-column label="物料类别" align="center" prop="category" />
        <el-table-column label="安全库存" align="center" prop="safetyStock" />
        <el-table-column label="标准单价" align="center" prop="standardPrice" />
        <el-table-column label="海关HS编码" align="center" prop="hsCode" />
        <el-table-column label="原产国代码" align="center" prop="originCountry" />
        <el-table-column label="单件毛重(kg)" align="center" prop="weight" />
        <el-table-column label="单件体积(m3)" align="center" prop="volume" />
        <el-table-column label="状态" align="center" prop="status" />
        <el-table-column label="备注" align="center" prop="remark" />
        <el-table-column label="操作" align="center" class-name="small-padding fixed-width">
          <template #default="scope">
            <el-tooltip content="修改" placement="top">
              <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['erp:item:edit']"></el-button>
            </el-tooltip>
            <el-tooltip content="删除" placement="top">
              <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['erp:item:remove']"></el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>

      <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />
    </el-card>
    <!-- 添加或修改物料主数据对话框 -->
    <el-dialog :title="dialog.title" v-model="dialog.visible" width="500px" append-to-body>
      <el-form ref="itemFormRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="物料编码" prop="itemCode">
          <el-input v-model="form.itemCode" placeholder="请输入物料编码" />
        </el-form-item>
        <el-form-item label="物料名称" prop="itemName">
          <el-input v-model="form.itemName" placeholder="请输入物料名称" />
        </el-form-item>
        <el-form-item label="规格型号" prop="spec">
          <el-input v-model="form.spec" placeholder="请输入规格型号" />
        </el-form-item>
        <el-form-item label="计量单位" prop="unit">
          <el-input v-model="form.unit" placeholder="请输入计量单位" />
        </el-form-item>
        <el-form-item label="物料类别" prop="category">
          <el-input v-model="form.category" placeholder="请输入物料类别" />
        </el-form-item>
        <el-form-item label="安全库存" prop="safetyStock">
          <el-input-number v-model="form.safetyStock" controls-position="right" />
        </el-form-item>
        <el-form-item label="标准单价" prop="standardPrice">
          <el-input-number v-model="form.standardPrice" controls-position="right" />
        </el-form-item>
        <el-form-item label="海关HS编码" prop="hsCode">
          <el-input v-model="form.hsCode" placeholder="请输入海关HS编码" />
        </el-form-item>
        <el-form-item label="原产国代码" prop="originCountry">
          <el-input v-model="form.originCountry" placeholder="请输入原产国代码" />
        </el-form-item>
        <el-form-item label="单件毛重(kg)" prop="weight">
          <el-input-number v-model="form.weight" controls-position="right" />
        </el-form-item>
        <el-form-item label="单件体积(m3)" prop="volume">
          <el-input-number v-model="form.volume" controls-position="right" />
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

<script setup name="Item" lang="ts">
import {
  addItem,
  delItem,
  getItem,
  listItem,
  updateItem
} from '@/api/erp/item';
import { ItemForm, ItemQuery, ItemVO } from '@/api/erp/item/types';
import { useLoading } from '@/hooks/async/useLoading';
import { useFormDialog } from '@/hooks/dialog/useFormDialog';
import { useSearchReset } from '@/hooks/form/useSearchReset';
import { useSearchToggle } from '@/hooks/form/useSearchToggle';
import { useTableSelection } from '@/hooks/table/useTableSelection';
import modal from '@/plugins/modal';
import { download as requestDownload } from '@/utils/request';



const itemList = ref<ItemVO[]>([]);
const buttonLoading = ref(false);
const { loading, withLoading } = useLoading(true);
const { showSearch } = useSearchToggle();
const total = ref(0);

const queryFormRef = ref<ElFormInstance>();
const itemFormRef = ref<ElFormInstance>();

const initFormData: ItemForm = {
  id: undefined,
  itemCode: undefined,
  itemName: undefined,
  spec: undefined,
  unit: undefined,
  category: undefined,
  safetyStock: undefined,
  standardPrice: undefined,
  hsCode: undefined,
  originCountry: undefined,
  weight: undefined,
  volume: undefined,
  status: undefined,
  createDept: undefined,
  createBy: undefined,
  createTime: undefined,
  updateBy: undefined,
  updateTime: undefined,
  remark: undefined,
}
const data = reactive<PageData<ItemForm, ItemQuery>>({
  form: { ...initFormData },
  queryParams: {
    pageNum: 1,
    pageSize: 10,
    itemCode: undefined,
    itemName: undefined,
    spec: undefined,
    unit: undefined,
    category: undefined,
    safetyStock: undefined,
    standardPrice: undefined,
    hsCode: undefined,
    originCountry: undefined,
    weight: undefined,
    volume: undefined,
    status: undefined,
    params: {
    }
  },
  rules: {
id: [
      { required: true, message: "主键不能为空", trigger: "change" }
    ],
itemCode: [
      { required: true, message: "物料编码不能为空", trigger: "blur" }
    ],
itemName: [
      { required: true, message: "物料名称不能为空", trigger: "blur" }
    ],
  }
});

const { queryParams, form, rules } = toRefs(data);
const { ids, single, multiple, handleSelectionChange } = useTableSelection<ItemVO>(item => item.id);
const { dialog, resetForm: reset, openDialog, showDialog, closeDialog } = useFormDialog({
  form,
  formRef: itemFormRef,
  initialFormData: initFormData
});

/** 查询物料主数据列表 */
const getList = async () => {
  await withLoading(async () => {
    const res = await listItem(queryParams.value);
    itemList.value = res.data?.rows;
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
  openDialog('添加物料主数据');
};

/** 修改按钮操作 */
const handleUpdate = async (row?: Partial<ItemVO>) => {
  reset();
  const selectedId = row?.id || ids.value[0];
  const res = await getItem(selectedId);
  Object.assign(form.value, res.data);
  showDialog('修改物料主数据');
};

/** 提交按钮 */
const submitForm = () => {
  itemFormRef.value?.validate(async (valid: boolean) => {
    if (valid) {
      buttonLoading.value = true;
      if (form.value.id) {
        await updateItem(form.value).finally(() => (buttonLoading.value = false));
      } else {
        await addItem(form.value).finally(() => (buttonLoading.value = false));
      }
      modal.msgSuccess('操作成功');
      closeDialog();
      await getList();
    }
  });
};

/** 删除按钮操作 */
const handleDelete = async (row?: Partial<ItemVO>) => {
  const selectedIds = row?.id || ids.value;
  await modal.confirm('是否确认删除物料主数据编号为"' + selectedIds + '"的数据项？');
  await delItem(selectedIds);
  modal.msgSuccess('删除成功');
  await getList();
};

/** 导出按钮操作 */
const handleExport = () => {
  requestDownload(
    'erp/item/export',
    {
      ...queryParams.value
    },
    `item_${new Date().getTime()}.xlsx`
  );
};



onMounted(() => {
  getList();
});
</script>

