<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api, formatTime } from "../api";

const lastRun = inject("lastRun");
const meters = ref([]);
const orders = ref([]);
const spares = ref([]);
const error = ref("");

async function load() {
  error.value = "";
  try {
    const [meterBody, spareBody] = await Promise.all([api.maintenance(), api.spares()]);
    meters.value = meterBody.data || [];
    orders.value = meterBody.orders || [];
    spares.value = spareBody.data || [];
  } catch (err) {
    error.value = err.message || "无法读取保养和备件";
  }
}

onMounted(load);
watch(lastRun, load);
</script>

<template>
  <p v-if="error" class="banner error">{{ error }}</p>
  <section class="panel">
    <h2>保养工单</h2>
    <p v-if="!orders.length" class="empty">还没有保养工单。运行小时进入预警后，下一轮诊断会在这里生成。</p>
    <table v-else>
      <thead>
        <tr>
          <th>工单</th>
          <th>设备</th>
          <th>动作</th>
          <th>优先级</th>
          <th>状态</th>
          <th>负责人</th>
          <th>时间</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="order in orders" :key="order.order_number">
          <td>{{ order.order_number }}</td>
          <td>{{ order.device_id }}</td>
          <td>{{ order.maintenance_action }}</td>
          <td>{{ order.priority }}</td>
          <td><span class="badge" :class="order.status">{{ order.status }}</span></td>
          <td>{{ order.assigned_to }}</td>
          <td>{{ formatTime(order.timestamp) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
  <section class="panel">
    <h2>运行小时</h2>
    <p v-if="!meters.length" class="empty">还没有运行时间。</p>
    <table v-else>
      <thead>
        <tr>
          <th>设备</th>
          <th>内容</th>
          <th>周期</th>
          <th>已运行</th>
          <th>剩余</th>
          <th>负责人</th>
          <th>状态</th>
          <th>未关闭工单</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="meter in meters" :key="meter.device_id">
          <td>{{ meter.device_id }}</td>
          <td>{{ meter.task }}</td>
          <td>{{ meter.interval_hours }} 小时</td>
          <td>{{ meter.hours }}</td>
          <td>{{ meter.remaining_hours }}</td>
          <td>{{ meter.assigned_to }}</td>
          <td><span class="badge" :class="meter.state">{{ meter.state }}</span></td>
          <td>{{ meter.open_order ? `${meter.open_order} · ${meter.open_status}` : "没有" }}</td>
        </tr>
      </tbody>
    </table>
  </section>
  <section class="panel">
    <h2>备件和占用</h2>
    <p v-if="!spares.length" class="empty">还没有备件台账。</p>
    <div v-else class="scroll">
    <table>
      <thead>
        <tr>
          <th>备件</th>
          <th>适用</th>
          <th>故障</th>
          <th>在库</th>
          <th>采购天数</th>
          <th>未关闭占用</th>
          <th>同类未关闭故障</th>
          <th>最近工单</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="part in spares" :key="part.id">
          <td>{{ part.part_name }}</td>
          <td>{{ part.device_id || part.device_type }}</td>
          <td>{{ part.fault_type }}</td>
          <td>{{ part.stock }}</td>
          <td>{{ part.lead_days }}</td>
          <td>
            <template v-if="part.holders && part.holders.length">
              <div v-for="item in part.holders" :key="item.order_number">
                {{ item.order_number }} · {{ item.device_id }} · {{ item.status }}
                <span v-if="item.spare_note"> · {{ item.spare_note }}</span>
              </div>
            </template>
            <span v-else>没有未关闭工单占用</span>
          </td>
          <td>
            <template v-if="part.related && part.related.length">
              <div v-for="item in part.related" :key="item.order_number">
                {{ item.order_number }} · {{ item.device_id }} · {{ item.maintenance_action }}
              </div>
            </template>
            <span v-else>没有</span>
          </td>
          <td v-if="part.recent_order">
            {{ part.recent_order.order_number }} · {{ part.recent_order.status }}
            <span v-if="part.recent_order.spare_note"> · {{ part.recent_order.spare_note }}</span>
          </td>
          <td v-else>没有工单用过</td>
        </tr>
      </tbody>
    </table>
    </div>
  </section>
</template>
