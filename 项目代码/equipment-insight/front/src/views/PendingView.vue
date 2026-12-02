<script setup>
defineProps({
  title: { type: String, required: true },
  summary: { type: String, required: true },
});
</script>

<template>
  <section>
    <h1>{{ title }}</h1>
    <p>{{ summary }}</p>
    <div class="notice">这一版没有这个业务的接口。页面不补示例记录，也不能在这里保存、派工、出库或放行。</div>
  </section>
</template>
