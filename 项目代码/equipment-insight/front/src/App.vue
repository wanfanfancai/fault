<script setup>
import { ref } from "vue";
import { currentActor, saveActor } from "./api";

const actor = ref(currentActor());

function keep() {
  saveActor(actor.value);
}
</script>

<template>
  <div class="shell">
    <aside>
      <div class="brand">设备智察</div>
      <p>Equipment Insight</p>
      <nav>
        <RouterLink to="/alert-rules">报警规则管理</RouterLink>
        <RouterLink to="/alerts">报警记录管理</RouterLink>
        <RouterLink to="/analysis-reports">智能研判报告</RouterLink>
      </nav>
    </aside>
    <main>
      <header>
        <strong>工业设备实时监测、告警与智能辅助分析</strong>
        <label>当前人员 <input v-model="actor" @input="keep" placeholder="与 MES_ACTORS 中的姓名一致" /></label>
      </header>
      <RouterView />
    </main>
  </div>
</template>
