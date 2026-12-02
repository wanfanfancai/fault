<script setup>
import { onMounted, reactive, ref } from "vue";
import { api } from "../api";

const rows = ref([]);
const message = ref("");
const loadFailed = ref(false);
const editingId = ref("");
const expectedVersion = ref(0);
const form = reactive({
  name: "",
  plant_id: "",
  product_key: "",
  device_id: "",
  channel: "temperature",
  operator: ">=",
  threshold: 80,
  recovery_threshold: "",
  duration_count: 3,
  silence_seconds: 300,
  acknowledge_seconds: "",
  escalation_post: "",
  effective_start: "",
  effective_end: "",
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
    recovery_threshold: form.recovery_threshold === "" ? null : Number(form.recovery_threshold),
    duration_count: Number(form.duration_count),
    silence_seconds: Number(form.silence_seconds),
    acknowledge_seconds: form.acknowledge_seconds === "" ? null : Number(form.acknowledge_seconds),
    escalation_post: form.escalation_post,
    effective_start: form.effective_start || null,
    effective_end: form.effective_end || null,
    enabled: true,
    recipients: form.post ? [{ post: form.post, channel: form.channel_name, address: "" }] : [],
  };
}

function edit(row) {
  const rule = row.definition;
  editingId.value = row.id;
  expectedVersion.value = row.version;
  form.name = rule.name;
  form.plant_id = rule.plant_id;
  form.product_key = rule.product_key;
  form.device_id = rule.device_id || "";
  form.channel = rule.channel;
  form.operator = rule.operator;
  form.threshold = rule.threshold;
  form.recovery_threshold = rule.recovery_threshold ?? "";
  form.duration_count = rule.duration_count;
  form.silence_seconds = rule.silence_seconds;
  form.acknowledge_seconds = rule.acknowledge_seconds ?? "";
  form.escalation_post = rule.escalation_post || "";
  form.effective_start = rule.effective_start || "";
  form.effective_end = rule.effective_end || "";
  form.post = rule.recipients?.[0]?.post || "";
  form.channel_name = rule.recipients?.[0]?.channel || "inbox";
}

async function load() {
  message.value = "";
  loadFailed.value = false;
  try {
    const body = await api("/alert-rules?page=1&page_size=50");
    rows.value = body.items;
  } catch (error) {
    loadFailed.value = true;
    rows.value = [];
    message.value = error.message;
  }
}

async function saveRule() {
  message.value = "";
  try {
    if (editingId.value) {
      await api(`/alert-rules/${editingId.value}`, {
        method: "PUT",
        body: JSON.stringify({ expected_version: expectedVersion.value, rule: payload() }),
      });
      editingId.value = "";
    } else {
      await api("/alert-rules", { method: "POST", body: JSON.stringify(payload()) });
    }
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
    <form @submit.prevent="saveRule">
      <label>名称 <input v-model="form.name" required /></label>
      <label>工厂 <input v-model="form.plant_id" required /></label>
      <label>产品型号 <input v-model="form.product_key" required /></label>
      <label>设备编号 <input v-model="form.device_id" placeholder="空着表示通用规则" /></label>
      <label>通道 <input v-model="form.channel" required /></label>
      <label>比较
        <select v-model="form.operator"><option value=">=">高于或等于</option><option value="<">低于</option></select>
      </label>
      <label>阈值 <input v-model="form.threshold" type="number" step="any" required /></label>
      <label>恢复阈值 <input v-model="form.recovery_threshold" type="number" step="any" placeholder="不填则回到报警线以内才算恢复" /></label>
      <label>连续条数 <input v-model="form.duration_count" type="number" min="1" required /></label>
      <label>沉默秒数 <input v-model="form.silence_seconds" type="number" min="0" required /></label>
      <label>未接手升级秒数 <input v-model="form.acknowledge_seconds" type="number" min="1" placeholder="不填则不升级" /></label>
      <label>升级岗位 <input v-model="form.escalation_post" placeholder="只通知这个岗位，不派工" /></label>
      <label>生效起点 <input v-model="form.effective_start" placeholder="22:00:00，两项都空表示全天" /></label>
      <label>生效终点 <input v-model="form.effective_end" placeholder="06:00:00" /></label>
      <label>通知岗位 <input v-model="form.post" placeholder="不填则只记告警，不假装已通知" /></label>
      <label>渠道
        <select v-model="form.channel_name"><option value="inbox">站内</option><option value="sms">短信</option></select>
      </label>
      <button type="submit">{{ editingId ? "保存修改" : "保存规则" }}</button>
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
            <button v-if="!row.archived" type="button" @click="edit(row)">修改</button>
            <button v-if="!row.archived" type="button" @click="archive(row)">归档</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="loadFailed">规则列表查询失败，这不是零条规则。</p>
    <p v-else>还没有规则。</p>
  </section>
</template>
