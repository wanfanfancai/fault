<script setup>
import { inject, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import * as echarts from "echarts";
import { api } from "../api";

const lastRun = inject("lastRun");
const devices = ref([]);
const deviceId = ref("");
const hours = ref("6");
const error = ref("");
const pointCount = ref(0);
const chartEl = ref(null);
let chart;

function rowsOf(body) {
  return body?.data || [];
}

async function loadDevices() {
  const body = await api.devices();
  devices.value = body.data || [];
  if (!deviceId.value && devices.value.length) {
    deviceId.value = devices.value[0].device_id;
  }
}

async function loadLogs() {
  error.value = "";
  try {
    if (!devices.value.length) await loadDevices();
    const params = { hours: hours.value, limit: "300" };
    if (deviceId.value) params.device_id = deviceId.value;
    const body = await api.sensorLogs(params);
    const rows = rowsOf(body).slice().reverse();
    pointCount.value = rows.length;
    await nextTick();
    draw(rows);
  } catch (err) {
    error.value = err.message || "无法读取传感器日志";
  }
}

function draw(rows) {
  if (!chartEl.value) return;
  if (!chart) chart = echarts.init(chartEl.value);
  chart.setOption({
    color: ["#b42318", "#0f6b4c", "#a15c07", "#1d4e89"],
    tooltip: { trigger: "axis" },
    legend: { top: 0 },
    grid: { left: 48, right: 24, top: 40, bottom: 32 },
    xAxis: { type: "category", data: rows.map((row) => String(row.timestamp).slice(11, 19)) },
    yAxis: { type: "value", splitLine: { lineStyle: { color: "#e6eeea" } } },
    series: [
      { name: "温度", type: "line", showSymbol: false, data: rows.map((row) => row.temperature) },
      { name: "振动", type: "line", showSymbol: false, data: rows.map((row) => row.vibration) },
      { name: "电流", type: "line", showSymbol: false, data: rows.map((row) => row.current) },
      { name: "压力", type: "line", showSymbol: false, data: rows.map((row) => row.pressure) },
    ],
  });
}

watch([deviceId, hours, lastRun], () => {
  if (deviceId.value) loadLogs();
});

onMounted(loadLogs);
onBeforeUnmount(() => chart?.dispose());
</script>

<template>
  <section class="panel">
    <div class="toolbar">
      <select v-model="deviceId">
        <option v-for="device in devices" :key="device.device_id" :value="device.device_id">
          {{ device.device_id }} · {{ device.device_type }}
        </option>
      </select>
      <select v-model="hours">
        <option value="1">近 1 小时</option>
        <option value="6">近 6 小时</option>
        <option value="24">近 24 小时</option>
      </select>
      <button class="ghost" type="button" @click="loadLogs">刷新曲线</button>
    </div>
    <p v-if="error" class="error-text">{{ error }}</p>
    <p v-else-if="!pointCount" class="empty">曲线来自已入库的传感器日志。还没有点过「全流程诊断」时，这里是空的。</p>
    <div ref="chartEl" class="chart"></div>
  </section>
</template>
