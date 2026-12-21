<template>
  <div class="erp-page p-2 page-shell erp-stockBalance-page">
    <ErpPageHeader title="库存余额" description="按物料、仓库和批次查询现存数量与锁定量" />
    <div class="search-wrap">
      <el-card shadow="hover" class="search-panel" :class="{ 'is-collapsed': !showSearch }">
        <template #header>
          <div class="panel-heading search-panel-toggle" @click.stop="showSearch = !showSearch">
            <div><h3>筛选条件</h3></div>
          </div>
        </template>
        <el-form ref="queryFormRef" :model="queryParams" :inline="true" class="query-form">
            <el-form-item label="物料ID" prop="itemId">
              <el-input v-model.trim="queryParams.itemId" inputmode="numeric" clearable />
            </el-form-item>
            <el-form-item label="仓库ID" prop="warehouseId">
              <el-input v-model.trim="queryParams.warehouseId" inputmode="numeric" clearable />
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
            <el-button type="warning" plain icon="Download" @click="handleExport" v-hasPermi="['erp:stockBalance:export']">导出</el-button>
            <right-toolbar v-model:show-search="showSearch" :search="false" @query-table="getList"></right-toolbar>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" border class="data-table" :data="stockBalanceList">
        <el-table-column label="主键" align="center" prop="id" />
        <el-table-column label="物料ID" align="center" prop="itemId" />
        <el-table-column label="仓库ID" align="center" prop="warehouseId" />
        <el-table-column label="批次号" align="center" prop="batchNo" />
        <el-table-column label="现有数量" align="center" prop="qty" />
        <el-table-column label="锁定数量" align="center" prop="lockedQty" />
        <el-table-column label="操作" align="center" width="88">
          <template #default="{ row }">
            <el-button v-hasPermi="['erp:stockBalance:query']" link type="primary" @click="showDetails(row.id)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />
    </el-card>
    <el-dialog v-model="detailVisible" title="库存余额详情" width="500px" append-to-body>
      <el-descriptions v-if="detail" :column="1" border>
        <el-descriptions-item label="物料 ID">{{ detail.itemId }}</el-descriptions-item>
        <el-descriptions-item label="仓库 ID">{{ detail.warehouseId }}</el-descriptions-item>
        <el-descriptions-item label="批次号">{{ detail.batchNo }}</el-descriptions-item>
        <el-descriptions-item label="现有数量">{{ detail.qty }}</el-descriptions-item>
        <el-descriptions-item label="锁定数量">{{ detail.lockedQty }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup name="StockBalance" lang="ts">
import { getStockBalance, listStockBalance } from '@/api/erp/stockBalance';
import type { StockBalanceQuery, StockBalanceVO } from '@/api/erp/stockBalance/types';
import { useLoading } from '@/hooks/async/useLoading';
import { useSearchReset } from '@/hooks/form/useSearchReset';
import { useSearchToggle } from '@/hooks/form/useSearchToggle';
import { download as requestDownload } from '@/utils/request';

const stockBalanceList = ref<StockBalanceVO[]>([]);
const total = ref(0);
const { loading, withLoading } = useLoading(true);
const { showSearch } = useSearchToggle();
const queryFormRef = ref<ElFormInstance>();
const queryParams = ref<StockBalanceQuery>({
  pageNum: 1,
  pageSize: 10,
  itemId: undefined,
  warehouseId: undefined,
  batchNo: undefined
});
const detail = ref<StockBalanceVO>();
const detailVisible = ref(false);

const getList = async () => {
  await withLoading(async () => {
    const res = await listStockBalance(queryParams.value);
    stockBalanceList.value = res.data?.rows ?? [];
    total.value = res.data?.total ?? 0;
  });
};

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
  afterReset: () => {
    handleQuery();
  }
});

const showDetails = async (id: string | number) => {
  const res = await getStockBalance(id);
  detail.value = res.data;
  detailVisible.value = true;
};

/** 导出按钮操作 */
const handleExport = () => {
  requestDownload(
    '/erp/stockBalance/export',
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

