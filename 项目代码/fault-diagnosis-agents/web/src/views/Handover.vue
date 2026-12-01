<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api, formatTime } from "../api";

const lastRun = inject("lastRun");
const sheet = ref(null);
const error = ref("");
const message = ref("");

async function load() {
  error.value = "";
  try {
    const body = await api.handover();
    sheet.value = body.data;
  } catch (err) {
    error.value = err.message || "无法读取交班单";
  }
}

async function confirmShift() {
  error.value = "";
  message.value = "";
  try {
    await api.confirmHandover();
    message.value = "本班交接已确认";
    await load();
  } catch (err) {
    error.value = err.message || "交班确认失败";
  }
}

async function finishCalibration(item) {
  error.value = "";
  message.value = "";
  try {
    await api.completeCalibration(item.device_id, item.channel);
    message.value = `${item.device_name} ${item.channel}已校准，下次到期已写回`;
    await load();
  } catch (err) {
    error.value = err.message || "校准回写失败";
  }
}

onMounted(load);
watch(lastRun, load);
</script>

<template>
  <p v-if="error" class="banner error">{{ error }}</p>
  <p v-if="message" class="banner">{{ message }}</p>
  <template v-if="sheet">
    <div class="toolbar">
      <button class="primary" type="button" @click="confirmShift">确认交班</button>
      <span v-if="sheet.last_confirmation">上次确认 {{ formatTime(sheet.last_confirmation.timestamp) }} · {{ sheet.last_confirmation.confirmer }}</span>
    </div>
    <section v-if="sheet.last_confirmation && sheet.last_confirmation.payload" class="panel">
      <h2>上一班移交</h2>
      <p>严重设备：{{ sheet.last_confirmation.payload.critical_devices.join("、") || "无" }}</p>
      <p>紧急工单：{{ sheet.last_confirmation.payload.urgent_orders.join("、") || "无" }}</p>
      <p>未放行：{{ sheet.last_confirmation.payload.quality_holds.join("、") || "无" }}</p>
      <p>待校准：{{ sheet.last_confirmation.payload.calibrations.join("、") || "无" }}</p>
    </section>
    <section class="panel">
      <h2>严重设备</h2>
      <p v-if="!sheet.critical_devices.length" class="empty">当前没有严重设备。</p>
      <table v-else>
        <thead>
          <tr>
            <th>设备</th>
            <th>名称</th>
            <th>产线</th>
            <th>状态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="device in sheet.critical_devices" :key="device.device_id">
            <td>{{ device.device_id }}</td>
            <td>{{ device.device_name }}</td>
            <td>{{ device.line_name }}</td>
            <td><span class="badge 严重">严重</span></td>
          </tr>
        </tbody>
      </table>
    </section>
    <section class="panel">
      <h2>未关闭的紧急工单</h2>
      <p v-if="!sheet.urgent_orders.length" class="empty">没有还在处理的紧急工单。</p>
      <table v-else>
        <thead>
          <tr>
            <th>时间</th>
            <th>设备</th>
            <th>故障</th>
            <th>动作</th>
            <th>状态</th>
            <th>指派</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="order in sheet.urgent_orders" :key="order.order_number">
            <td>{{ formatTime(order.timestamp) }}</td>
            <td>{{ order.device_id }}</td>
            <td>{{ order.fault_type }}</td>
            <td>{{ order.maintenance_action }}</td>
            <td><span class="badge" :class="order.status">{{ order.status }}</span></td>
            <td>{{ order.assigned_to }}</td>
          </tr>
        </tbody>
      </table>
    </section>
    <section class="panel">
      <h2>未放行的质量风险</h2>
      <p v-if="!sheet.quality_holds.length" class="empty">在制工单都已放行或关闭。</p>
      <table v-else>
        <thead>
          <tr>
            <th>工单</th>
            <th>产品</th>
            <th>产线</th>
            <th>状态</th>
            <th>建议</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in sheet.quality_holds" :key="item.id">
            <td>{{ item.production_order }}</td>
            <td>{{ item.product }} × {{ item.quantity }}</td>
            <td>{{ item.line_name }}</td>
            <td><span class="badge" :class="item.status">{{ item.status }}</span></td>
            <td>{{ item.action }}</td>
          </tr>
        </tbody>
      </table>
    </section>
    <section class="panel">
      <h2>待校准</h2>
      <p v-if="!(sheet.due_calibrations || []).length" class="empty">传感器都在有效期内。</p>
      <table v-else>
        <thead>
          <tr>
            <th>设备</th>
            <th>通道</th>
            <th>到期日</th>
            <th>状态</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in sheet.due_calibrations" :key="`${item.device_id}-${item.channel}`">
            <td>{{ item.device_name }}</td>
            <td>{{ item.channel }}</td>
            <td>{{ item.due_date }}</td>
            <td><span class="badge" :class="item.state">{{ item.state }}</span></td>
            <td><button class="ghost" type="button" @click="finishCalibration(item)">完成校准</button></td>
          </tr>
        </tbody>
      </table>
    </section>
  </template>
</template>
