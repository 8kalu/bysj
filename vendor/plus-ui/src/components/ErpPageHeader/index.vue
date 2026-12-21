<template>
  <header class="erp-page-header">
    <div class="erp-page-header__text">
      <h1>{{ title }}</h1>
      <p v-if="description">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="erp-page-header__actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup lang="ts">
defineProps<{ title: string; description?: string }>();
</script>

<style scoped>
.erp-page-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px 24px;
  padding: 4px 0 6px;
}

.erp-page-header__text {
  min-width: 0;
}

.erp-page-header h1 {
  margin: 0;
  color: var(--app-text-title);
  font-size: clamp(21px, 2vw, 27px);
  font-weight: 700;
  line-height: 1.3;
}

.erp-page-header p {
  margin: 5px 0 0;
  color: var(--app-text-muted);
  font-size: 13px;
  line-height: 1.55;
}

.erp-page-header__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.erp-page-header__actions :deep(.el-button + .el-button) {
  margin-left: 0;
}
</style>
