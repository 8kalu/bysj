<template>
  <div class="erp-page app-container">
    <ErpPageHeader title="库存预警" description="按安全库存查看缺口与补货优先级" />
    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button plain icon="Refresh" :loading="loading" @click="load">刷新</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button plain icon="ShoppingCart" @click="go('/erp/po')">去采购</el-button>
      </el-col>
      <el-col :span="18">
        <span class="tip">
          共 <b class="danger">{{ list.length }}</b> 项可用量低于安全库存，合计缺口
          <b class="danger">{{ totalShortage }}</b>
        </span>
      </el-col>
    </el-row>

    <el-table v-loading="loading" :data="list" border>
      <el-table-column label="物料编码" prop="itemCode" width="130" />
      <el-table-column label="物料名称" prop="itemName" min-width="180" show-overflow-tooltip />
      <el-table-column label="规格" prop="spec" width="120" show-overflow-tooltip />
      <el-table-column label="单位" prop="unit" width="70" align="center" />
      <el-table-column label="仓库" prop="warehouseName" width="110" />
      <el-table-column label="现存量" prop="qty" width="100" align="right" />
      <el-table-column label="锁定量" prop="lockedQty" width="100" align="right" />
      <el-table-column label="可用量" width="100" align="right">
        <template #default="{ row }">
          <span class="danger">{{ row.availableQty }}</span>
        </template>
      </el-table-column>
      <el-table-column label="安全库存" prop="safetyStock" width="100" align="right" />
      <el-table-column label="缺口" width="100" align="right">
        <template #default="{ row }">
          <b class="danger">{{ row.shortage }}</b>
        </template>
      </el-table-column>
    </el-table>

    <el-empty v-if="!loading && !list.length" description="没有预警物料，库存健康" />
  </div>
</template>

<script setup name="StockAlert" lang="ts">
import { getStockAlerts } from '@/api/erp/dashboard';

const router = useRouter();
const loading = ref(false);
const list = ref<any[]>([]);

const totalShortage = computed(() =>
  list.value.reduce((s, r) => s + Number(r.shortage || 0), 0).toFixed(2)
);

async function load() {
  loading.value = true;
  try {
    const res: any = await getStockAlerts();
    list.value = res.data || [];
  } finally {
    loading.value = false;
  }
}

const go = (path: string) => router.push(path);

onMounted(load);
</script>

<style scoped>
.danger {
  color: var(--el-color-danger);
}
.tip {
  font-size: 13px;
  color: #606266;
  line-height: 32px;
}
</style>
