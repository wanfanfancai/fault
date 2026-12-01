<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api, formatTime } from "../api";

const lastRun = inject("lastRun");
const status = ref(null);
const devices = ref([]);
const error = ref("");
const loading = ref(true);

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const [statusBody, deviceBody] = await Promise.all([api.status(), api.devices()]);
    status.value = statusBody.data;
    devices.value = deviceBody.data || [];
  } catch (err) {
    error.value = err.message || "无法读取运行状态";
  } finally {
    loading.value = false;
  }
}

watch(lastRun, () => load());
onMounted(load);
</script>

<template>
  <div>
    <div class="toolbar">
      <button class="ghost" type="button" @click="load">刷新</button>
      <span v-if="status?.last_update">最近统计 {{ formatTime(status.last_update) }}</span>
    </div>
    <p v-if="loading" class="empty">正在读取设备状态…</p>
    <p v-else-if="error" class="error-text">{{ error }}</p>
    <template v-else>
      <section class="grid">
        <article class="card">
          <div class="label">设备数</div>
          <div class="value">{{ status.total_devices }}</div>
        </article>
        <article class="card">
          <div class="label">严重</div>
          <div class="value danger">{{ status.critical_alerts }}</div>
        </article>
        <article class="card">
          <div class="label">警告</div>
          <div class="value warn">{{ status.warning_alerts }}</div>
        </article>
        <article class="card">
          <div class="label">正常</div>
          <div class="value ok">{{ status.normal_devices }}</div>
        </article>
        <article class="card">
          <div class="label">无数据</div>
          <div class="value">{{ status.no_data_devices || 0 }}</div>
        </article>
      </section>
      <section class="panel">
        <h2>设备清单</h2>
        <p v-if="!devices.length" class="empty">还没有设备数据。</p>
        <table v-else>
          <thead>
            <tr>
              <th>设备</th>
              <th>名称</th>
              <th>产线</th>
              <th>校准</th>
              <th>当前标记</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="device in devices" :key="device.device_id">
              <td>{{ device.device_id }}</td>
              <td>{{ device.device_name }}</td>
              <td>{{ device.line_name }}</td>
              <td><span class="badge" :class="device.calibration || '有效'">{{ device.calibration || "有效" }}</span></td>
              <td><span class="badge" :class="device.status">{{ device.status }}</span></td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
