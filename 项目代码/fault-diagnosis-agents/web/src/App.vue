<script setup>
import { computed, onMounted, provide, ref } from "vue";
import { useRoute } from "vue-router";
import { api } from "./api";

const route = useRoute();
const title = computed(() => route.meta.title || "运行总览");
const online = ref(false);
const running = ref(false);
const banner = ref("");
const bannerError = ref(false);
const lastRun = ref(null);

provide("lastRun", lastRun);

async function refreshHealth() {
  try {
    await api.health();
    online.value = true;
  } catch {
    online.value = false;
  }
}

async function runDiagnosis() {
  banner.value = "";
  bannerError.value = false;
  running.value = true;
  try {
    const result = await api.runDiagnosis();
    lastRun.value = result.data;
    const summary = result.data?.monitor_summary || {};
    const recovered = result.data?.recovered_devices || [];
    const recoveredText = recovered.length ? `，恢复采样 ${recovered.join("、")}` : "";
    banner.value = `诊断完成：检查 ${summary.total_devices || 0} 台，严重 ${summary.critical_alerts || 0}，警告 ${summary.warning_alerts || 0}，工单 ${result.data?.work_order_count || 0} 张（含保养 ${result.data?.pm_count || 0} 张），质量风险 ${result.data?.quality_alert_count || 0} 条，能耗偏高 ${result.data?.energy_abnormal_count || 0} 台，安灯 ${result.data?.andon_count || 0} 条${recoveredText}。`;
  } catch (error) {
    bannerError.value = true;
    banner.value = error.message || "诊断失败";
  } finally {
    running.value = false;
  }
}

onMounted(refreshHealth);
</script>

<template>
  <div class="shell">
    <aside class="side">
      <div class="brand">
        <strong>设备诊断控制台</strong>
        <span>Vue3 · FastAPI · PostgreSQL</span>
      </div>
      <nav class="nav">
        <section class="nav-group">
          <p>监测</p>
          <router-link to="/">运行总览</router-link>
          <router-link to="/monitor">实时监控</router-link>
        </section>
        <section class="nav-group">
          <p>维修</p>
          <router-link to="/diagnosis">故障诊断</router-link>
          <router-link to="/orders">维修工单</router-link>
          <router-link to="/upkeep">保养备件</router-link>
        </section>
        <section class="nav-group">
          <p>生产</p>
          <router-link to="/lines">产线影响</router-link>
          <router-link to="/quality">质量风险</router-link>
          <router-link to="/energy">能耗</router-link>
        </section>
        <section class="nav-group">
          <p>复盘</p>
          <router-link to="/handover">班次交接</router-link>
          <router-link to="/reports">报告复盘</router-link>
          <router-link to="/workflow">诊断流程</router-link>
        </section>
      </nav>
    </aside>
    <main class="main">
      <header class="top">
        <div>
          <p class="eyebrow">Industrial fault diagnosis</p>
          <h1>{{ title }}</h1>
        </div>
        <div class="actions">
          <span class="pill" :class="online ? 'ok' : 'down'">{{ online ? "接口在线" : "接口离线" }}</span>
          <button class="ghost" type="button" @click="refreshHealth">检查连接</button>
          <button class="primary" type="button" :disabled="running || !online" @click="runDiagnosis">
            {{ running ? "诊断进行中…" : "全流程诊断" }}
          </button>
        </div>
      </header>
      <p v-if="banner" class="banner" :class="{ error: bannerError }">{{ banner }}</p>
      <router-view />
    </main>
  </div>
</template>
