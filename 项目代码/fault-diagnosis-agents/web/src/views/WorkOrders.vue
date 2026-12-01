<script setup>
import { computed, inject, onMounted, ref, watch } from "vue";
import { api } from "../api";

const lastRun = inject("lastRun");
const orders = ref([]);
const status = ref("");
const kind = ref("");
const error = ref("");

const nextStatus = {
  待处理: [
    { label: "开始处理", value: "进行中" },
    { label: "取消", value: "已取消" },
  ],
  进行中: [
    { label: "完成", value: "已完成" },
    { label: "取消", value: "已取消" },
  ],
};

const visibleOrders = computed(() => orders.value.filter((order) => !kind.value || order.order_kind === kind.value));

function actionsFor(order) {
  if (order.maintenance_action === "停机待料" && order.status === "待处理") {
    return [
      { label: "到货派工", payload: { arrive: true } },
      { label: "取消", payload: { status: "已取消" } },
    ];
  }
  if (order.escalation && order.escalation.includes("已升级") && !order.acknowledged) {
    return [
      ...(nextStatus[order.status] || []).map((item) => ({ label: item.label, payload: { status: item.value } })),
      { label: "班长确认", payload: { ack: true } },
    ];
  }
  if (order.check_stage === "待复测" && order.status === "进行中") {
    return [
      { label: "复测仍异常", payload: { check: "复测仍异常" } },
      { label: "复测正常", payload: { check: "复测正常" } },
      { label: "取消", payload: { status: "已取消" } },
    ];
  }
  if (order.check_stage === "待核查刀具" && order.status === "进行中") {
    return [
      { label: "刀具锥孔正常", payload: { check: "刀具正常" } },
      { label: "刀具异常", payload: { check: "刀具异常" } },
      { label: "取消", payload: { status: "已取消" } },
    ];
  }
  return (nextStatus[order.status] || []).map((item) => ({ label: item.label, payload: { status: item.value } }));
}

function noteOf(order) {
  return [order.repeat_note, order.spare_note, order.escalation].filter(Boolean).join("；");
}

async function changeStatus(order, payload) {
  error.value = "";
  try {
    await api.updateWorkOrder(order.order_number, payload);
    await load();
  } catch (err) {
    error.value = err.message || "工单状态更新失败";
  }
}

async function load() {
  error.value = "";
  try {
    const params = { limit: "80" };
    if (status.value) params.status = status.value;
    const body = await api.workOrders(params);
    orders.value = body.data || [];
  } catch (err) {
    error.value = err.message || "无法读取工单";
  }
}

watch(status, load);
watch(lastRun, () => load());
onMounted(load);
</script>

<template>
  <section class="panel">
    <div class="toolbar">
      <select v-model="kind">
        <option value="">全部类型</option>
        <option value="故障">故障</option>
        <option value="保养">保养</option>
        <option value="能耗">能耗</option>
      </select>
      <select v-model="status">
        <option value="">全部状态</option>
        <option value="待处理">待处理</option>
        <option value="进行中">进行中</option>
        <option value="已完成">已完成</option>
        <option value="已取消">已取消</option>
      </select>
      <button class="ghost" type="button" @click="load">刷新</button>
    </div>
    <p v-if="error" class="error-text">{{ error }}</p>
    <p v-else-if="!visibleOrders.length" class="empty">没有符合条件的工单。继续运行的设备不会生成工单。</p>
    <table v-else>
      <thead>
        <tr>
          <th>类型</th>
          <th>设备</th>
          <th>故障 / 保养</th>
          <th>动作</th>
          <th>优先级</th>
          <th>状态</th>
          <th>指派</th>
          <th>备注</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="order in visibleOrders" :key="order.order_number">
          <td>{{ order.order_kind }}</td>
          <td>{{ order.device_id }}</td>
          <td>{{ order.fault_type }}</td>
          <td><span class="badge" :class="order.maintenance_action">{{ order.maintenance_action }}</span></td>
          <td><span class="badge" :class="order.priority">{{ order.priority }}</span></td>
          <td><span class="badge" :class="order.status">{{ order.status }}</span></td>
          <td>{{ order.assigned_to }}</td>
          <td>{{ noteOf(order) || "—" }}</td>
          <td class="actions-cell">
            <button
              v-for="action in actionsFor(order)"
              :key="action.label"
              class="ghost"
              type="button"
              @click="changeStatus(order, action.payload)"
            >
              {{ action.label }}
            </button>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
