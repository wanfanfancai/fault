import { createRouter, createWebHistory } from "vue-router";
import Overview from "./views/Overview.vue";
import Monitor from "./views/Monitor.vue";
import Diagnosis from "./views/Diagnosis.vue";
import WorkOrders from "./views/WorkOrders.vue";
import Reports from "./views/Reports.vue";
import Workflow from "./views/Workflow.vue";
import Lines from "./views/Lines.vue";
import Quality from "./views/Quality.vue";
import Energy from "./views/Energy.vue";
import Upkeep from "./views/Upkeep.vue";
import Handover from "./views/Handover.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "overview", component: Overview, meta: { title: "运行总览" } },
    { path: "/monitor", name: "monitor", component: Monitor, meta: { title: "实时监控" } },
    { path: "/diagnosis", name: "diagnosis", component: Diagnosis, meta: { title: "故障诊断" } },
    { path: "/orders", name: "orders", component: WorkOrders, meta: { title: "维修工单" } },
    { path: "/upkeep", name: "upkeep", component: Upkeep, meta: { title: "保养备件" } },
    { path: "/lines", name: "lines", component: Lines, meta: { title: "产线影响" } },
    { path: "/quality", name: "quality", component: Quality, meta: { title: "质量风险" } },
    { path: "/energy", name: "energy", component: Energy, meta: { title: "能耗" } },
    { path: "/handover", name: "handover", component: Handover, meta: { title: "班次交接" } },
    { path: "/reports", name: "reports", component: Reports, meta: { title: "报告复盘" } },
    { path: "/workflow", name: "workflow", component: Workflow, meta: { title: "诊断流程" } },
  ],
});

export default router;
