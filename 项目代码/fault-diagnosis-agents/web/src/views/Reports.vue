<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api, formatTime } from "../api";

const lastRun = inject("lastRun");
const reports = ref([]);
const selectedId = ref(null);
const error = ref("");

const selected = ref(null);

async function load() {
  error.value = "";
  try {
    const body = await api.reports({ limit: "20" });
    reports.value = body.data || [];
    if (!selectedId.value && reports.value.length) {
      selectedId.value = reports.value[0].id;
    }
    selected.value = reports.value.find((item) => item.id === selectedId.value) || reports.value[0] || null;
  } catch (err) {
    error.value = err.message || "无法读取报告";
  }
}

function choose(report) {
  selectedId.value = report.id;
  selected.value = report;
}

watch(lastRun, () => load());
onMounted(load);
</script>

<template>
  <p v-if="error" class="error-text">{{ error }}</p>
  <p v-else-if="!reports.length" class="empty">还没有报告。完成一次有异常的诊断后，会生成风险报告和日报。</p>
  <div v-else class="split">
    <aside class="panel report-list">
      <button
        v-for="report in reports"
        :key="report.id"
        type="button"
        :class="{ active: selected?.id === report.id }"
        @click="choose(report)"
      >
        <strong>{{ report.title }}</strong>
        <div>{{ report.report_type }} · {{ formatTime(report.timestamp) }}</div>
      </button>
    </aside>
    <article v-if="selected" class="panel">
      <h2>{{ selected.title }}</h2>
      <p class="empty">{{ selected.summary }}</p>
      <div class="report-body">{{ selected.content }}</div>
    </article>
  </div>
</template>
