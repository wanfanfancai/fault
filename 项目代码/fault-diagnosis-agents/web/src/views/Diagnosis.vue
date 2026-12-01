<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api, formatProbability, formatTime } from "../api";

const lastRun = inject("lastRun");
const logs = ref([]);
const error = ref("");

async function load() {
  error.value = "";
  try {
    const body = await api.faultLogs({ limit: "50" });
    logs.value = body.data || [];
  } catch (err) {
    error.value = err.message || "无法读取故障记录";
  }
}

function caution(log) {
  const line = String(log.diagnosis_detail || "")
    .split("\n")
    .find((item) => item.includes("仅供参考") || item.includes("即将"));
  return line || "—";
}

watch(lastRun, () => load());
onMounted(load);
</script>

<template>
  <section v-if="lastRun" class="grid">
    <article class="card">
      <div class="label">本次诊断</div>
      <div class="value">{{ lastRun.diagnosis_count }}</div>
    </article>
    <article class="card">
      <div class="label">本次工单</div>
      <div class="value">{{ lastRun.work_order_count }}</div>
    </article>
    <article class="card">
      <div class="label">本次报告</div>
      <div class="value">{{ lastRun.report_count }}</div>
    </article>
    <article class="card">
      <div class="label">异常参数</div>
      <div class="value warn">{{ lastRun.monitor_summary?.total_anomalies || 0 }}</div>
    </article>
  </section>
  <section class="panel">
    <h2>故障记录</h2>
    <p v-if="error" class="error-text">{{ error }}</p>
    <p v-else-if="!logs.length" class="empty">还没有故障记录。点右上角「全流程诊断」后，异常设备会出现在这里。</p>
    <table v-else>
      <thead>
        <tr>
          <th>时间</th>
          <th>设备</th>
          <th>级别</th>
          <th>主故障</th>
          <th>概率</th>
          <th>说明</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="log in logs" :key="log.id">
          <td>{{ formatTime(log.timestamp) }}</td>
          <td>{{ log.device_id }}</td>
          <td><span class="badge" :class="log.alert_level">{{ log.alert_level }}</span></td>
          <td>{{ log.fault_type }}</td>
          <td>{{ formatProbability(log.probability) }}</td>
          <td>{{ caution(log) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
