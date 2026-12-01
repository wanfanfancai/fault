<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api } from "../api";

const lastRun = inject("lastRun");
const lines = ref([]);
const error = ref("");
const loading = ref(true);
const pieces = ref({});
const message = ref("");

async function load() {
  error.value = "";
  loading.value = true;
  try {
    const body = await api.lines();
    lines.value = body.data || [];
  } catch (err) {
    error.value = err.message;
  } finally {
    loading.value = false;
  }
}

function lossText(line) {
  if (!line.loss_pieces) return "—";
  const amount = Number(line.loss_amount || 0).toLocaleString("zh-CN");
  const booked = line.loss_status === "未结" ? "，已入账" : "";
  return `${line.loss_pieces} 件，约 ${amount} 元${booked}`;
}

function advice(line) {
  if (line.release === "待首件") return "传感器已恢复，待首件合格后才能继续生产";
  if (line.release === "暂停放行") return "暂停放行，设备恢复后还要做首件";
  if (line.release === "加严抽检") return "可以生产，该工单改为加严抽检";
  if (line.kind === "公用" && line.status === "严重") return "公用工程严重异常，机加和装配都受影响";
  if (line.kind === "公用" && line.status === "警告") return "公用工程有警告，两条产线改为加强点检";
  if (line.affected_by_utility && !line.problem_devices.length) {
    return line.status === "严重"
      ? "本线设备正常，因公用工程异常建议暂停放行"
      : "本线设备正常，公用工程有警告，加强点检";
  }
  if (line.status === "严重") return "建议停线，先处理严重设备再恢复放行";
  if (line.status === "警告") return "维持生产，安排当班点检";
  return "本线可以继续生产";
}

async function report(batch) {
  error.value = "";
  message.value = "";
  try {
    const count = Number(pieces.value[batch.order_no]);
    const body = await api.reportOutput(batch.order_no, count);
    message.value = `${batch.product}已报工 ${count} 件，剩余 ${body.data.remaining} 件`;
    pieces.value[batch.order_no] = "";
    await load();
  } catch (err) {
    error.value = err.message || "报工失败";
  }
}

onMounted(load);
watch(lastRun, load);
</script>

<template>
  <p v-if="error" class="banner error">{{ error }}</p>
  <p v-if="message" class="banner">{{ message }}</p>
  <section class="panel">
    <h2>产线影响</h2>
    <p v-if="loading" class="empty">正在读取产线状态…</p>
    <p v-else-if="!lines.length" class="empty">还没有产线数据。</p>
    <table v-else>
      <thead>
        <tr>
          <th>车间</th>
          <th>产线</th>
          <th>在制工单</th>
          <th>异常设备</th>
          <th>状态</th>
          <th>放行</th>
          <th>停线损失</th>
          <th>建议</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="line in lines" :key="line.line_id">
          <td>{{ line.workshop }}</td>
          <td>{{ line.line_name }}</td>
          <td>
            <div v-if="!(line.batches || []).length">{{ line.orders.length ? line.orders.join("、") : "—" }}</div>
            <div v-for="batch in line.batches || []" :key="batch.order_no" class="batch-row">
              <div>{{ batch.order_no }} {{ batch.product }} 剩余 {{ batch.remaining }}/{{ batch.quantity }}</div>
              <div v-if="batch.remaining > 0" class="toolbar">
                <input v-model="pieces[batch.order_no]" class="search" type="number" min="1" :max="batch.remaining" placeholder="件数" />
                <button class="ghost" type="button" @click="report(batch)">报工</button>
              </div>
            </div>
          </td>
          <td>{{ line.problem_devices.length ? line.problem_devices.join("、") : "—" }}</td>
          <td><span class="badge" :class="line.status">{{ line.status }}</span></td>
          <td><span class="badge" :class="line.release || '可生产'">{{ line.release || "可生产" }}</span></td>
          <td>{{ lossText(line) }}</td>
          <td>{{ advice(line) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
