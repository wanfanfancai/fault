import { createApp } from "vue";
import { createRouter, createWebHistory } from "vue-router";
import App from "./App.vue";
import RulesView from "./views/RulesView.vue";
import AlertsView from "./views/AlertsView.vue";
import ReportsView from "./views/ReportsView.vue";
import "./styles.css";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", redirect: "/alert-rules" },
    { path: "/alert-rules", component: RulesView },
    { path: "/alerts", component: AlertsView },
    { path: "/analysis-reports", component: ReportsView },
  ],
});

createApp(App).use(router).mount("#app");
