"""Multi-agent fault diagnosis workflow."""

from typing import Dict, List, TypedDict
from langgraph.graph import StateGraph, END
from agents import MonitorAgent, DiagnoseAgent, PlannerAgent, ReportAgent
from business.operations import settle_plant
from utils.logger import logger


class WorkflowState(TypedDict, total=False):
    sensor_data_list: List[Dict]
    monitor_results: List[Dict]
    diagnosis_results: List[Dict]
    maintenance_plans: List[Dict]
    work_orders: List[Dict]
    reports: List[Dict]
    monitor_summary: Dict
    plant: Dict
    energy_records: List[Dict]
    fault_orders: List[Dict]
    pm_orders: List[Dict]
    energy_orders: List[Dict]
    quality_saved: List[Dict]
    lines: List[Dict]
    loss_changes: List[Dict]
    stocks: List[Dict]
    meters: List[Dict]
    fault_follow_ups: List[Dict]
    error: str


class DiagnosisWorkflow:

    def __init__(self):
        self.monitor_agent = MonitorAgent()
        self.diagnose_agent = DiagnoseAgent()
        self.planner_agent = PlannerAgent()
        self.report_agent = ReportAgent()

        self.workflow = self._build_workflow()
        logger.info("Diagnosis workflow initialized")

    def _build_workflow(self) -> StateGraph:

        workflow = StateGraph(WorkflowState)

        workflow.add_node("monitor", self._monitor_node)
        workflow.add_node("diagnose", self._diagnose_node)
        workflow.add_node("plan", self._plan_node)
        workflow.add_node("report", self._report_node)
        workflow.add_node("settle", self._settle_node)

        workflow.set_entry_point("monitor")
        workflow.add_conditional_edges(
            "monitor",
            self._should_diagnose,
            {"diagnose": "diagnose", "settle": "settle", "end": END}
        )
        workflow.add_edge("diagnose", "plan")
        workflow.add_edge("plan", "report")
        workflow.add_edge("report", "settle")
        workflow.add_edge("settle", END)

        return workflow.compile()

    def _monitor_node(self, state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        try:
            sensor_data_list = state.get("sensor_data_list", [])

            logger.info(f"Monitor node processing {len(sensor_data_list)} devices")

            monitor_results = self.monitor_agent.batch_analyze(sensor_data_list)
            monitor_summary = self.monitor_agent.get_summary(monitor_results)

            recovered = set((state.get("plant") or {}).get("recovered_devices") or [])
            for item in monitor_results:
                if item.get("device_id") in recovered:
                    item["recovery_note"] = "上一轮维修已完成，本轮按恢复后数据监测"
            state["monitor_results"] = monitor_results
            state["monitor_summary"] = monitor_summary

            logger.info(
                f"Monitor completed: {monitor_summary['total_devices']} devices, "
                f"{monitor_summary['critical_alerts']} critical, "
                f"{monitor_summary['warning_alerts']} warnings"
            )

        except Exception as e:
            logger.error(f"Error in monitor node: {str(e)}")
            state["error"] = f"Monitor error: {str(e)}"

        return state

    def _should_diagnose(self, state: WorkflowState) -> str:
        if state.get("error"):
            return "end"
        monitor_results = state.get("monitor_results", [])
        has_anomalies = any(r.get("requires_diagnosis") for r in monitor_results)
        if not has_anomalies:
            logger.info("No anomalies detected, settling the plant state")
            return "settle"
        logger.info("Anomalies detected, proceeding to diagnosis")
        return "diagnose"

    def _diagnose_node(self, state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        try:
            sensor_data_list = state.get("sensor_data_list", [])
            monitor_results = state.get("monitor_results", [])

            logger.info("Diagnose node starting fault analysis")

            diagnosis_results = self.diagnose_agent.batch_diagnose(
                sensor_data_list,
                monitor_results
            )
            plant = state.get("plant") or {}
            notes = plant.get("calibration_notes") or {}
            open_orders = plant.get("open_fault_orders") or {}
            for diagnosis in diagnosis_results:
                extra = []
                note = notes.get(diagnosis.get("device_id"))
                if note:
                    extra.append(note)
                existing = open_orders.get(diagnosis.get("device_id"))
                if existing:
                    extra.append(f"已有未关闭工单 {existing}")
                if extra:
                    diagnosis["diagnosis_detail"] = (
                        (diagnosis.get("diagnosis_detail") or "").rstrip()
                        + "\n"
                        + "\n".join(extra)
                    ).strip()

            state["diagnosis_results"] = diagnosis_results

            logger.info(f"Diagnosis completed: {len(diagnosis_results)} faults analyzed")

        except Exception as e:
            logger.error(f"Error in diagnose node: {str(e)}")
            state["error"] = f"Diagnose error: {str(e)}"

        return state

    def _plan_node(self, state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        try:
            diagnosis_results = state.get("diagnosis_results", [])

            logger.info("Plan node creating maintenance strategies")

            maintenance_plans = self.planner_agent.batch_plan(diagnosis_results)

            state["maintenance_plans"] = maintenance_plans

            logger.info(f"Planning completed: {len(maintenance_plans)} plans created")

        except Exception as e:
            logger.error(f"Error in plan node: {str(e)}")
            state["error"] = f"Plan error: {str(e)}"

        return state

    def _report_node(self, state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        try:
            maintenance_plans = state.get("maintenance_plans", [])
            diagnosis_results = state.get("diagnosis_results", [])
            monitor_summary = state.get("monitor_summary", {})

            logger.info("Report node generating work orders and reports")

            work_orders = self.report_agent.batch_generate_work_orders(maintenance_plans)

            reports = []

            if diagnosis_results:
                risk_report = self.report_agent.generate_risk_report(
                    diagnosis_results,
                    monitored_count=monitor_summary.get("total_devices", len(diagnosis_results)),
                )
                reports.append(risk_report)

            daily_report = self.report_agent.generate_daily_report(
                monitor_summary,
                len(diagnosis_results),
                len(work_orders)
            )
            reports.append(daily_report)

            state["work_orders"] = work_orders
            state["reports"] = reports

            logger.info(
                f"Reporting completed: {len(work_orders)} work orders, "
                f"{len(reports)} reports generated"
            )

        except Exception as e:
            logger.error(f"Error in report node: {str(e)}")
            state["error"] = f"Report error: {str(e)}"

        return state

    def _settle_node(self, state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        try:
            logger.info("Settle node writing maintenance, quality, and loss back into the plant")
            settled = settle_plant(
                state.get("work_orders") or [],
                state.get("sensor_data_list") or [],
                state.get("monitor_results") or [],
                state.get("plant") or {},
            )
            state.update(settled)
        except Exception as e:
            logger.error(f"Error in settle node: {str(e)}")
            state["error"] = f"Settle error: {str(e)}"
        return state

    async def run(self, sensor_data_list: List[Dict], plant: Dict = None) -> Dict:
        """Run the complete diagnosis workflow."""
        logger.info("Starting diagnosis workflow")

        initial_state = {
            "sensor_data_list": sensor_data_list,
            "monitor_results": [],
            "diagnosis_results": [],
            "maintenance_plans": [],
            "work_orders": [],
            "reports": [],
            "monitor_summary": {},
            "plant": plant or {},
            "energy_records": [],
            "fault_orders": [],
            "pm_orders": [],
            "energy_orders": [],
            "quality_saved": [],
            "lines": [],
            "loss_changes": [],
            "stocks": [],
            "meters": [],
            "fault_follow_ups": [],
            "error": "",
        }

        try:
            result = self.workflow.invoke(initial_state)
            if result.get("error"):
                logger.warning(f"Workflow completed with error: {result['error']}")
            else:
                logger.info("Diagnosis workflow completed successfully")
            return result
        except Exception as e:
            logger.error(f"Workflow execution error: {str(e)}")
            return {
                **initial_state,
                "error": f"Workflow error: {str(e)}"
            }

    def get_workflow_graph(self) -> str:
        try:
            return str(self.workflow.get_graph())
        except Exception as e:
            logger.error(f"Error getting workflow graph: {str(e)}")
            return "Workflow graph not available"
