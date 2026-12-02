import { createApp } from "vue";
import { createRouter, createWebHistory } from "vue-router";
import App from "./App.vue";
import PendingView from "./views/PendingView.vue";
import { menuGroups } from "./menu";
import "./styles.css";

const routes = [{ path: "/", redirect: "/alert-rules" }];
for (const group of menuGroups) {
  for (const item of group.items) {
    routes.push(
      item.view
        ? { path: item.to, component: item.view }
        : { path: item.to, component: PendingView, props: { title: item.label, summary: item.summary } },
    );
  }
}

const router = createRouter({
  history: createWebHistory(),
  routes,
});

createApp(App).use(router).mount("#app");
