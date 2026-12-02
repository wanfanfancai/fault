<script setup>
import { ref } from "vue";
import { currentActor, saveActor } from "./api";
import { menuGroups } from "./menu";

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
        <div v-for="group in menuGroups" :key="group.title" class="menu-group">
          <div class="menu-title">{{ group.title }}</div>
          <RouterLink v-for="item in group.items" :key="item.to" :to="item.to">{{ item.label }}</RouterLink>
        </div>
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
