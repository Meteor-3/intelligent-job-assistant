<template>
  <div class="not-found-view card">
    <h1>页面不存在</h1>
    <p>你访问的地址无效，请返回首页或从侧边栏重新进入。</p>
    <el-button
      type="primary"
      @click="$router.push('/')"
    >
      返回首页
    </el-button>
  </div>
</template>

<style lang="scss" scoped>
.not-found-view {
  max-width: 640px;
  margin: 48px auto;
  text-align: center;
  padding: var(--space-2xl);

  h1 {
    margin: 0 0 var(--space-sm);
    font-size: $font-size-2xl;
    color: var(--color-text);
  }

  p {
    margin: 0 0 var(--space-lg);
    color: var(--color-text-muted);
  }
}
</style>
