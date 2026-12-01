<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api, formatProbability, formatTime } from "../api";

const lastRun = inject("lastRun");
const runs = ref([]);
const selected = ref(null);
const record = ref(null);
const error = ref("");

const trace = () => record.value?.trace || null;

async function loadTrace() {
  if (!selected.value) {
    record.value = null;
    return;
  }
  const body = await api.workflowRun(selected.value);
  record.value = body.data;
}

async function loadList(pickNewest = false) {
  error.value = "";
  try {
    const body = await api.workflowRuns();
    runs.value = body.data || [];
    const newest = runs.value[0]?.id || null;
    const current = Number(selected.value);
    const stillThere = runs.value.some((item) => item.id === current);
    if (pickNewest || !selected.value || !stillThere) {
      if (current === newest) await loadTrace();
      else selected.value = newest;
    } else {
      await loadTrace();
    }
  } catch (err) {
    error.value = err.message || "无法读取诊断记录";
  }
}

function money(value) {
  const number = Number(value);
  if (!number) return "";
  return `约 ${number.toLocaleString("zh-CN")} 元`;
}

onMounted(() => loadList(true));
watch(selected, () => {
  loadTrace().catch((err) => {
    error.value = err.message || "无法读取这条诊断";
  });
});
watch(lastRun, () => loadList(true));
</script>

<template>
  <p v-if="error" class="banner error">{{ error }}</p>
  <p v-if="!error && !runs.length" class="empty">还没有诊断记录。点右上角全流程诊断后，巡检、诊断、规划、工单和收口会出现在这里。</p>
  <p v-else-if="!record" class="empty">正在读取这条诊断…</p>
  <template v-else-if="record && trace()">
    <div class="toolbar">
      <select v-model="selected" class="run-select">
        <option v-for="run in runs" :key="run.id" :value="run.id">
          {{ formatTime(run.timestamp) }}
        </option>
      </select>
      <span>{{ trace().summary }}</span>
    </div>

    <section class="panel">
      <h2>1. 巡检</h2>
      <p v-if="!trace().monitor.length" class="empty">本轮 {{ trace().normal_count }} 台都在阈值以内。</p>
      <template v-else>
        <p class="hint">另有 {{ trace().normal_count }} 台在阈值以内。</p>
        <table>
          <thead>
            <tr>
              <th>设备</th>
              <th>级别</th>
              <th>越过阈值</th>
              <th>恢复</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in trace().monitor" :key="row.device_id">
              <td>{{ row.device_id }}</td>
              <td><span class="badge" :class="row.alert_level">{{ row.alert_level }}</span></td>
              <td>{{ (row.anomalies || []).join("；") || "—" }}</td>
              <td>{{ row.recovery_note || "—" }}</td>
            </tr>
          </tbody>
        </table>
      </template>
    </section>

    <section class="panel">
      <h2>2. 诊断</h2>
      <p v-if="!trace().diagnoses.length" class="empty">本轮没有异常设备，诊断没有执行。</p>
      <table v-else>
        <thead>
          <tr>
            <th>设备</th>
            <th>级别</th>
            <th>主故障</th>
            <th>概率</th>
            <th>结论</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in trace().diagnoses" :key="row.device_id">
            <td>{{ row.device_id }}</td>
            <td><span class="badge" :class="row.alert_level">{{ row.alert_level }}</span></td>
            <td>{{ row.primary_fault }}</td>
            <td>{{ formatProbability(row.probability) }}</td>
            <td class="trace-detail">{{ row.detail || "—" }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section class="panel">
      <h2>3. 规划</h2>
      <p v-if="!trace().plans.length" class="empty">诊断没有执行，规划没有执行。</p>
      <div v-else class="stack">
        <article v-for="row in trace().plans" :key="row.device_id" class="card step">
          <strong>{{ row.device_id }} · {{ row.primary_fault }} · {{ row.maintenance_action }} · {{ row.priority }}</strong>
          <p v-if="row.estimated_cost || row.estimated_time">
            {{ row.estimated_cost }}<span v-if="row.estimated_time"> · {{ row.estimated_time }}</span>
          </p>
          <p v-if="row.strategy" class="trace-detail">{{ row.strategy }}</p>
        </article>
      </div>
    </section>

    <section class="panel">
      <h2>4. 工单和报告</h2>
      <p v-if="(trace().reused_orders || []).length">
        沿用未关闭工单
        {{ trace().reused_orders.map((row) => `${row.device_id} ${row.order_number}（${row.fault_type}）`).join("；") }}
      </p>
      <p v-if="!trace().orders.length && !(trace().reused_orders || []).length" class="empty">本轮没有新建故障工单。</p>
      <table v-else>
        <thead>
          <tr>
            <th>工单</th>
            <th>设备</th>
            <th>故障</th>
            <th>动作</th>
            <th>优先级</th>
            <th>负责人</th>
            <th>备件</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in trace().orders" :key="row.order_number">
            <td>{{ row.order_number }}</td>
            <td>{{ row.device_id }}</td>
            <td>{{ row.fault_type }}</td>
            <td>{{ row.maintenance_action }}<span v-if="row.check_stage"> · {{ row.check_stage }}</span></td>
            <td>{{ row.priority }}</td>
            <td>{{ row.assigned_to }}</td>
            <td>{{ row.part_name || "—" }}<span v-if="row.spare_note"> · {{ row.spare_note }}</span></td>
          </tr>
        </tbody>
      </table>
      <p v-if="!(trace().reports || []).length" class="hint">本轮没有报告。</p>
      <article v-for="report in trace().reports" :key="report.title" class="card step">
        <strong>{{ report.report_type }} · {{ report.title }}</strong>
        <p class="trace-detail">{{ report.summary }}</p>
      </article>
    </section>

    <section class="panel">
      <h2>5. 收口</h2>
      <p v-if="trace().pm_orders.length">保养 {{ trace().pm_orders.map((row) => `${row.device_id} ${row.maintenance_action} ${row.order_number}`).join("；") }}</p>
      <p v-else class="hint">本轮没有新的保养单。</p>
      <p v-if="trace().energy_orders.length">能耗 {{ trace().energy_orders.map((row) => `${row.device_id} ${row.order_number}`).join("；") }}</p>
      <p v-else class="hint">本轮没有新的能耗工单。</p>
      <p v-if="trace().energy_high.length">
        电流偏高 {{ trace().energy_high.map((row) => `${row.device_id} ${Number(row.power_kw).toFixed(1)} kW`).join("；") }}
      </p>
      <table v-if="trace().lines.length">
        <thead>
          <tr>
            <th>产线</th>
            <th>设备状态</th>
            <th>放行</th>
            <th>停线损失</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="line in trace().lines" :key="line.line_name">
            <td>{{ line.line_name }}</td>
            <td><span class="badge" :class="line.status">{{ line.status }}</span></td>
            <td><span class="badge" :class="line.release">{{ line.release || "—" }}</span></td>
            <td>{{ money(line.loss_amount) }}<span v-if="line.loss_status === '未结'">，已入账</span></td>
          </tr>
        </tbody>
      </table>
      <table v-if="trace().quality.length">
        <thead>
          <tr>
            <th>生产订单</th>
            <th>产品</th>
            <th>状态</th>
            <th>原因设备</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in trace().quality" :key="row.production_order">
            <td>{{ row.production_order }}</td>
            <td>{{ row.product }}</td>
            <td><span class="badge" :class="row.status">{{ row.status }}</span></td>
            <td>{{ row.cause_devices || "—" }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </template>
</template>
