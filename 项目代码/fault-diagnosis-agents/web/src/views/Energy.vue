<script setup>
import { computed, inject, onMounted, ref, watch } from "vue";
import { api, formatTime } from "../api";

const lastRun = inject("lastRun");
const records = ref([]);
const error = ref("");

const latest = computed(() => {
  const seen = new Set();
  return records.value.filter((row) => {
    if (seen.has(row.device_id)) return false;
    seen.add(row.device_id);
    return true;
  });
});

const high = computed(() => latest.value.filter((row) => row.status === "偏高"));

async function load() {
  error.value = "";
  try {
    const body = await api.energy({ limit: "100" });
    records.value = body.data || [];
  } catch (err) {
    error.value = err.message;
  }
}

onMounted(load);
watch(lastRun, load);
</script>

<template>
  <p v-if="error" class="banner error">{{ error }}</p>
  <section class="grid">
    <article class="card">
      <div class="label">本次估算设备</div>
      <div class="value">{{ latest.length }}</div>
    </article>
    <article class="card">
      <div class="label">能耗偏高</div>
      <div class="value" :class="high.length ? 'bad' : 'ok'">{{ high.length }}</div>
    </article>
  </section>
  <section class="panel">
    <h2>能耗</h2>
    <p class="hint">按三相 380V、功率因数 0.85，从电流估算功率。高出该设备基准 15% 记为偏高。</p>
    <p v-if="!latest.length" class="empty">还没有能耗记录。先跑一次全流程诊断。</p>
    <table v-else>
      <thead>
        <tr>
          <th>时间</th>
          <th>设备</th>
          <th>产线</th>
          <th>电流 A</th>
          <th>功率 kW</th>
          <th>基准 kW</th>
          <th>偏差</th>
          <th>状态</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in latest" :key="row.id">
          <td>{{ formatTime(row.timestamp) }}</td>
          <td>{{ row.device_name }}</td>
          <td>{{ row.line_name }}</td>
          <td>{{ Number(row.current_a).toFixed(1) }}</td>
          <td>{{ Number(row.power_kw).toFixed(2) }}</td>
          <td>{{ Number(row.baseline_kw).toFixed(2) }}</td>
          <td>{{ Number(row.deviation_pct).toFixed(1) }}%</td>
          <td><span class="badge" :class="row.status === '偏高' ? '警告' : '正常'">{{ row.status }}</span></td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
