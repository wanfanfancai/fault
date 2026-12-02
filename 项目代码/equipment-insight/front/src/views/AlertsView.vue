<script setup>
import { onMounted, ref } from "vue";
import { api } from "../api";

const rows = ref([]);
const detail = ref(null);
const message = ref("");
const summary = ref("");
const loadFailed = ref(false);
const requestKeys = {};

async function load() {
  message.value = "";
  loadFailed.value = false;
  try {
    rows.value = (await api("/alerts?page=1&page_size=50")).items;
  } catch (error) {
    loadFailed.value = true;
    rows.value = [];
    message.value = error.message;
  }
}

async function reanalyze() {
  const event = detail.value.event;
  if (!requestKeys[event.id]) requestKeys[event.id] = crypto.randomUUID();
  try {
    await api(`/alerts/${event.id}/analyses`, {
      method: "POST",
      body: JSON.stringify({
        expected_version: event.version,
        request_key: requestKeys[event.id],
        note: "人工复评",
      }),
    });
    await open(event);
  } catch (error) {
    message.value = error.message;
  }
}

async function open(row) {
  message.value = "";
  try {
    detail.value = await api(`/alerts/${row.id}`);
  } catch (error) {
    message.value = error.message;
  }
}

async function acknowledge() {
  const event = detail.value.event;
  try {
    await api(`/alerts/${event.id}/acknowledge`, {
      method: "POST",
      body: JSON.stringify({ expected_version: event.version, note: "接手" }),
    });
    await open(event);
    await load();
  } catch (error) {
    message.value = error.message;
  }
}

async function feedback() {
  const event = detail.value.event;
  try {
    await api(`/alerts/${event.id}/feedback`, {
      method: "POST",
      body: JSON.stringify({ expected_version: event.version, summary: summary.value, evidence_refs: [] }),
    });
    summary.value = "";
    await open(event);
    await load();
  } catch (error) {
    message.value = error.message;
  }
}

async function closeAlert() {
  const event = detail.value.event;
  try {
    await api(`/alerts/${event.id}/close`, {
      method: "POST",
      body: JSON.stringify({ expected_version: event.version, note: "确认恢复后关闭" }),
    });
    await open(event);
    await load();
  } catch (error) {
    message.value = error.message;
  }
}

onMounted(load);
</script>

<template>
  <section>
    <h1>报警记录管理</h1>
    <p>接手、处理反馈和关闭是三件不同的事。没有处理后的新测点恢复，关闭会被拒绝。</p>
    <button type="button" @click="load">刷新</button>
    <p class="result">{{ message }}</p>
    <table v-if="rows.length">
      <thead><tr><th>设备</th><th>通道</th><th>状态</th><th>版本</th><th></th></tr></thead>
      <tbody>
        <tr v-for="row in rows" :key="row.id">
          <td>{{ row.device_id }}</td>
          <td>{{ row.channel }}</td>
          <td>{{ row.status }}</td>
          <td>{{ row.version }}</td>
          <td><button type="button" @click="open(row)">查看</button></td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="loadFailed">告警列表查询失败，这不是零条告警。</p>
    <p v-else>还没有告警。</p>
    <div v-if="detail" class="detail">
      <h2>{{ detail.event.device_id }} · {{ detail.event.status }}</h2>
      <p>版本 {{ detail.event.version }}。报告是否写完不改变这个状态。</p>
      <button type="button" @click="acknowledge" :disabled="detail.event.status === 'CLOSED'">接手</button>
      <form @submit.prevent="feedback">
        <label>处理反馈 <textarea v-model="summary" required /></label>
        <button type="submit">提交反馈</button>
      </form>
      <button type="button" @click="closeAlert">关闭</button>
      <button type="button" @click="reanalyze">人工复评</button>
      <p v-if="detail.event.evidence">触发值 {{ detail.event.evidence.trigger?.value }} {{ detail.event.evidence.trigger?.unit }}</p>
      <h3>通知</h3>
      <ul><li v-for="item in detail.notifications" :key="item.id">{{ item.post }} / {{ item.channel }} / {{ item.status }}<span v-if="item.receipt?.reason"> / {{ item.receipt.reason }}</span></li></ul>
      <h3>分析</h3>
      <ul>
        <li v-for="item in detail.analyses" :key="item.id">
          {{ item.status }}
          <span v-if="item.result?.reason"> / {{ item.result.reason }}</span>
          <span v-if="item.result?.message"> / {{ item.result.message }}</span>
        </li>
      </ul>
      <h3>反馈</h3>
      <ul><li v-for="item in detail.feedback" :key="item.id">{{ item.actor }}：{{ item.summary }}</li></ul>
    </div>
  </section>
</template>
