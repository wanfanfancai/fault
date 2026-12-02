import RulesView from "./views/RulesView.vue";
import AlertsView from "./views/AlertsView.vue";
import ReportsView from "./views/ReportsView.vue";

export const menuGroups = [
  {
    title: "设备",
    items: [
      {
        to: "/equipment",
        label: "设备管理",
        summary: "管设备台账、所在产线和责任人。机加、装配、动力站各看各的设备。",
      },
      {
        to: "/telemetry",
        label: "设备数据",
        summary: "看已经接入的测点。这一版测点从接口进入监测，页面还不列出原始采样。",
      },
      {
        to: "/runtime",
        label: "运行统计",
        summary: "用已经接入的测点算开机、停机和报警时长，给保养到期和班长看板用。",
      },
    ],
  },
  {
    title: "报警",
    items: [
      { to: "/alert-rules", label: "报警规则", view: RulesView },
      { to: "/alerts", label: "报警记录", view: AlertsView },
      { to: "/analysis-reports", label: "研判报告", view: ReportsView },
    ],
  },
  {
    title: "维修保障",
    items: [
      {
        to: "/repairs",
        label: "设备维修",
        summary: "故障维修单挂在已经成立的告警上。人确认后才派给张工、李工或王工，这一版不自动派工。",
      },
      {
        to: "/inspections",
        label: "点检",
        summary: "班前按设备逐项点检。超限仍走报警规则，漏检单独留记录，不当成维修已经完工。",
      },
      {
        to: "/maintenance",
        label: "保养",
        summary: "按运行台时到期才开保养单，和故障维修单分开。保养做完不关闭还开着的告警。",
      },
      {
        to: "/spares",
        label: "备件",
        summary: "报告只给出建议件。人在维修单上确认要换，钱工才出库。库存不够就停在待料。",
      },
    ],
  },
  {
    title: "生产协同",
    items: [
      {
        to: "/downtime",
        label: "停机与在制",
        summary: "告警挂到产线。机加看转向节，装配看前桥总成，动力站的告警标成同时影响两条产线。",
      },
      {
        to: "/quality-holds",
        label: "质量待检",
        summary: "严重告警期间加工的那一段标成待检。新测点恢复后，由陈工点合格才放行。",
      },
      {
        to: "/handover",
        label: "交接班",
        summary: "三个班长交班时清点未关闭告警、未完工维修、待领备件和待检批次。交班只移交，不清掉这些状态。",
      },
      {
        to: "/cases",
        label: "案例回写",
        summary: "告警关闭后的反馈，班长审核通过才进知识，供下次同设备、同规则的分析引用。",
      },
    ],
  },
];
