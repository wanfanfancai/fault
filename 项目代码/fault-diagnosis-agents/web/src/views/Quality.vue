<script setup>
import { inject, onMounted, ref, watch } from "vue";
import { api, formatTime } from "../api";

const lastRun = inject("lastRun");
const alerts = ref([]);
const error = ref("");

function actionsFor(item) {
  if (item.status === "加严抽检") return [{ label: "抽检合格", result: "抽检合格" }];
  if (item.status === "待首件") {
    return [
      { label: "首件合格", result: "首件合格" },
      { label: "首件不合格", result: "首件不合格" },
    ];
  }
  return [];
}

async function record(item, result) {
  error.value = "";
  try {
    await api.updateQuality(item.id, result);
    await load();
  } catch (err) {
    error.value = err.message || "质检结果保存失败";
  }
}

async function load() {
  error.value = "";
  try {
    const body = await api.qualityAlerts({ limit: "50" });
    alerts.value = body.data || [];
  } catch (err) {
    error.value = err.message;
  }
}

onMounted(load);
watch(lastRun, load);
</script>

<template>
  <p v-if="error" class="banner error">{{ error }}</p>
  <section class="panel">
    <h2>质量风险</h2>
    <p class="hint">严重异常先暂停放行。设备恢复后进入待首件，首件合格才放行。警告改为 20% 加严抽检，抽满 3 件合格后关闭。</p>
    <p v-if="!alerts.length" class="empty">当前没有质量风险。跑一次全流程诊断后，异常设备会关联到在制工单。</p>
    <table v-else>
      <thead>
        <tr>
          <th>时间</th>
          <th>工单</th>
          <th>产品</th>
          <th>状态</th>
          <th>检验</th>
          <th>依据</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in alerts" :key="item.id">
          <td>{{ formatTime(item.timestamp) }}</td>
          <td>{{ item.production_order }}</td>
          <td>{{ item.product }} × {{ item.quantity }}</td>
          <td>
            <span class="badge" :class="item.status">{{ item.status }}</span>
            <div v-if="item.status === '加严抽检'">已合格 {{ item.sample_passed }}/3</div>
            <div v-if="item.escalation">{{ item.escalation }}</div>
          </td>
          <td>{{ item.inspection_items || item.action }}</td>
          <td>{{ item.detail }}</td>
          <td class="actions-cell">
            <button
              v-for="action in actionsFor(item)"
              :key="action.result"
              class="ghost"
              type="button"
              @click="record(item, action.result)"
            >
              {{ action.label }}
            </button>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
