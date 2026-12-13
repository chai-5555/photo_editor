<script setup lang="ts">
const title = 'PhotoLab'
</script>

<template>
  <main class="splash">
    <h1>{{ title }}</h1>
    <p>数字信号与图像处理实践 · 工程初始化完成</p>
  </main>
</template>

<style scoped>
.splash {
  display: grid;
  place-items: center;
  align-content: center;
  gap: 6px;
  height: 100dvh;
}
h1 {
  margin: 0;
  font-size: 30px;
  letter-spacing: 0.02em;
}
p {
  margin: 0;
  color: #7e889b;
  font-size: 13px;
}
</style>
