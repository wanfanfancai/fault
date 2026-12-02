<script setup>
import { onMounted, ref } from "vue";
import { api } from "../api";

const rows = ref([]);
const message = ref("");
const loadFailed = ref(false);

async function load() {
  message.value = "";
  loadFailed.value = false;
  try {
    rows.value = (await api("/analysis-reports?page=1&page_size=50")).items;
  } catch (error) {
    loadFailed.value = true;
    rows.value = [];
    message.value = error.message;
  }
}

function citations(item) {
  return [...(item.supporting || []), ...(item.opposing || [])].map((ref) => ref.reference).filter(Boolean);
}

onMounted(load);
</script>

<template>
  <section>
    <h1>智能研判报告</h1>
    <p>只有历史窗口和模型结果都通过校验，这里才会出现报告。报告写完不表示设备已经恢复。</p>
    <button type="button" @click="load">刷新</button>
    <p class="result">{{ message }}</p>
    <article v-for="row in rows" :key="row.id">
      <h2>事件 {{ row.event_id }}</h2>
      <p v-for="item in row.content.result.hypotheses" :key="item.cause">
        假设：{{ item.cause }}
        <span v-if="citations(item).length">依据：{{ citations(item).join("，") }}</span>
      </p>
      <p v-for="item in row.content.result.suggestions" :key="item">建议：{{ item }}</p>
      <p v-for="item in row.content.result.uncertainties" :key="item">不确定：{{ item }}</p>
    </article>
    <p v-if="loadFailed">报告列表查询失败，这不是零条报告。</p>
    <p v-else-if="!rows.length">还没有通过校验的报告。</p>
  </section>
</template>
