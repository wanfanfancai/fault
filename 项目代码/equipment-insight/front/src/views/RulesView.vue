<script setup>
import { onMounted, reactive, ref } from "vue";
import { api } from "../api";

const rows = ref([]);
const message = ref("");
const form = reactive({
  name: "",
  plant_id: "",
  product_key: "",
  device_id: "",
  channel: "temperature",
  operator: ">=",
  threshold: 80,
  duration_count: 3,
  silence_seconds: 300,
  post: "",
  channel_name: "inbox",
});

function payload() {
  return {
    name: form.name,
    plant_id: form.plant_id,
    product_key: form.product_key,
    device_id: form.device_id.trim() || null,
    channel: form.channel,
    operator: form.operator,
    threshold: Number(form.threshold),
    duration_count: Number(form.duration_count),
    silence_seconds: Number(form.silence_seconds),
    enabled: true,
    recipients: form.post ? [{ post: form.post, channel: form.channel_name, address: "" }] : [],
  };
}

async function load() {
  message.value = "";
  try {
    const body = await api("/alert-rules?page=1&page_size=50");
    rows.value = body.items;
  } catch (error) {
    message.value = error.message;
  }
}

async function createRule() {
  message.value = "";
  try {
    await api("/alert-rules", { method: "POST", body: JSON.stringify(payload()) });
    await load();
  } catch (error) {
    message.value = error.message;
  }
}

async function setEnabled(row, enabled) {
  message.value = "";
  try {
    const action = enabled ? "enable" : "disable";
    await api(`/alert-rules/${row.id}/${action}`, {
      method: "POST",
      body: JSON.stringify({ expected_version: row.version, note: enabled ? "启用" : "停用" }),
    });
    await load();
  } catch (error) {
    message.value = error.message;
  }
}

async function archive(row) {
  message.value = "";
  try {
    await api(`/alert-rules/${row.id}?expected_version=${row.version}`, { method: "DELETE" });
    await load();
  } catch (error) {
    message.value = error.message;
  }
}

onMounted(load);
</script>

<template>
  <section>
    <h1>报警规则管理</h1>
    <p>专用规则覆盖同一设备、同一通道的通用规则。持续条件按采样条数累计，沉默只推迟重复通知。</p>
    <form @submit.prevent="createRule">
      <label>名称 <input v-model="form.name" required /></label>
      <label>工厂 <input v-model="form.plant_id" required /></label>
      <label>产品型号 <input v-model="form.product_key" required /></label>
      <label>设备编号 <input v-model="form.device_id" placeholder="空着表示通用规则" /></label>
      <label>通道 <input v-model="form.channel" required /></label>
      <label>比较
        <select v-model="form.operator"><option value=">=">高于或等于</option><option value="<">低于</option></select>
      </label>
      <label>阈值 <input v-model="form.threshold" type="number" step="any" required /></label>
      <label>连续条数 <input v-model="form.duration_count" type="number" min="1" required /></label>
      <label>沉默秒数 <input v-model="form.silence_seconds" type="number" min="0" required /></label>
      <label>通知岗位 <input v-model="form.post" placeholder="不填则只记告警，不假装已通知" /></label>
      <label>渠道
        <select v-model="form.channel_name"><option value="inbox">站内</option><option value="sms">短信</option></select>
      </label>
      <button type="submit">保存规则</button>
    </form>
    <p class="result">{{ message }}</p>
    <table v-if="rows.length">
      <thead><tr><th>名称</th><th>范围</th><th>条件</th><th>版本</th><th>状态</th><th></th></tr></thead>
      <tbody>
        <tr v-for="row in rows" :key="row.id">
          <td>{{ row.definition.name }}</td>
          <td>{{ row.definition.device_id || "通用" }} / {{ row.definition.channel }}</td>
          <td>{{ row.definition.operator }} {{ row.definition.threshold }}，连续 {{ row.definition.duration_count }} 条</td>
          <td>{{ row.version }}</td>
          <td>{{ row.archived ? "已归档" : row.enabled ? "启用" : "停用" }}</td>
          <td>
            <button v-if="!row.archived && row.enabled" type="button" @click="setEnabled(row, false)">停用</button>
            <button v-if="!row.archived && !row.enabled" type="button" @click="setEnabled(row, true)">启用</button>
            <button v-if="!row.archived" type="button" @click="archive(row)">归档</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else>还没有规则。</p>
  </section>
</template>
