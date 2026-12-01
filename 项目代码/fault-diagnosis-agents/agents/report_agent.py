"""Generate work orders and reports."""

from typing import Dict, List
from datetime import datetime
import uuid
from utils.logger import logger
from utils.llm_client import get_llm_client, SYSTEM_PROMPTS


class ReportAgent:

    def __init__(self):
        self.name = "ReportAgent"
        logger.info(f"{self.name} initialized")

    def generate_work_order(self, maintenance_plan: Dict) -> Dict:
        """Generate work order from maintenance plan."""
        device_id = maintenance_plan.get("device_id")
        order_number = self._generate_order_number(device_id)
        
        work_order = {
            "order_number": order_number,
            "device_id": device_id,
            "timestamp": datetime.utcnow(),
            "fault_type": maintenance_plan.get("primary_fault"),
            "maintenance_action": maintenance_plan.get("maintenance_action"),
            "priority": maintenance_plan.get("priority"),
            "status": "待处理",
            "description": self._generate_work_order_description(maintenance_plan),
            "assigned_to": self._assign_technician(maintenance_plan.get("priority")),
        }
        
        logger.info(f"{self.name} generated work order: {order_number}")
        
        return work_order
    
    def _generate_order_number(self, device_id: str) -> str:
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        unique_id = str(uuid.uuid4())[:8].upper()
        return f"WO-{device_id}-{timestamp}-{unique_id}"
    
    def _generate_work_order_description(self, maintenance_plan: Dict) -> str:
        description_lines = [
            f"设备ID: {maintenance_plan.get('device_id')}",
            f"告警级别: {maintenance_plan.get('alert_level')}",
            f"故障类型: {maintenance_plan.get('primary_fault')}",
            f"维修措施: {maintenance_plan.get('maintenance_action')}",
            f"优先级: {maintenance_plan.get('priority')}",
            "",
            "维修策略:",
            maintenance_plan.get("strategy", ""),
            "",
            f"预计成本: {maintenance_plan.get('estimated_cost')}",
            f"预计时长: {maintenance_plan.get('estimated_time')}",
        ]
        
        return "\n".join(description_lines)
    
    def _assign_technician(self, priority: str) -> str:
        if priority == "紧急":
            return "高级技师-张工"
        elif priority == "高":
            return "技师-李工"
        elif priority == "中":
            return "技师-王工"
        else:
            return "维护员-刘师傅"
    
    def generate_risk_report(self, diagnosis_results: List[Dict], monitored_count: int = None) -> Dict:
        """Generate risk assessment report."""
        monitored = monitored_count if monitored_count is not None else len(diagnosis_results)
        high_risk_devices = [
            d for d in diagnosis_results
            if d.get("alert_level") == "严重"
        ]
        
        medium_risk_devices = [
            d for d in diagnosis_results
            if d.get("alert_level") == "警告"
        ]
        
        report_content = self._generate_risk_report_content(
            diagnosis_results,
            high_risk_devices,
            medium_risk_devices,
            monitored,
        )
        
        risk_report = {
            "report_type": "风险报告",
            "timestamp": datetime.utcnow(),
            "title": f"设备风险评估报告 - {datetime.utcnow().strftime('%Y-%m-%d')}",
            "content": report_content,
            "summary": (
                f"共监测{monitored}台设备,其中{len(diagnosis_results)}台进入诊断,"
                f"发现{len(high_risk_devices)}台高危设备,{len(medium_risk_devices)}台中危设备"
            ),
            "created_by": "System",
        }
        
        logger.info(f"{self.name} generated risk report")
        
        return risk_report
    
    def _generate_risk_report_content(
        self,
        all_devices: List[Dict],
        high_risk: List[Dict],
        medium_risk: List[Dict],
        monitored_count: int,
    ) -> str:

        llm = get_llm_client()
        if llm.is_available():
            devices_info = "\n".join(
                f"  设备 {d.get('device_id')}: 故障={d.get('primary_fault')}, "
                f"置信度={d.get('primary_probability', 0):.1%}"
                for d in all_devices
            )
            user_prompt = (
                f"报告日期: {datetime.utcnow().strftime('%Y-%m-%d')}\n\n"
                f"监测设备: {monitored_count}台\n"
                f"进入诊断: {len(all_devices)}台\n"
                f"高危设备: {len(high_risk)}台\n"
                f"中危设备: {len(medium_risk)}台\n\n"
                f"设备详情:\n{devices_info}\n\n"
                f"请生成设备风险评估报告。"
            )
            content = llm.invoke(SYSTEM_PROMPTS["report_risk"], user_prompt)
            if content:
                return content

        content_lines = [
            "=" * 60,
            "设备风险评估报告",
            "=" * 60,
            f"报告时间: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "一、总体概况",
            f"  监测设备: {monitored_count}台",
            f"  进入诊断: {len(all_devices)}台",
            f"  高危设备: {len(high_risk)}台",
            f"  中危设备: {len(medium_risk)}台",
            "",
            "二、高危设备详情",
        ]
        
        if high_risk:
            for device in high_risk:
                content_lines.extend([
                    f"  设备ID: {device.get('device_id')}",
                    f"    故障类型: {device.get('primary_fault')}",
                    f"    置信度: {device.get('primary_probability', 0):.1%}",
                    f"    建议措施: 立即处理",
                    ""
                ])
        else:
            content_lines.append("  无高危设备")
            content_lines.append("")
        
        content_lines.append("三、中危设备详情")
        
        if medium_risk:
            for device in medium_risk:
                content_lines.extend([
                    f"  设备ID: {device.get('device_id')}",
                    f"    故障类型: {device.get('primary_fault')}",
                    f"    置信度: {device.get('primary_probability', 0):.1%}",
                    f"    建议措施: 24小时内处理",
                    ""
                ])
        else:
            content_lines.append("  无中危设备")
            content_lines.append("")
        
        content_lines.extend([
            "四、建议措施",
            "  1. 对高危设备立即安排停机检修",
            "  2. 对中危设备在24小时内安排维护",
            "  3. 加强设备日常巡检频率",
            "  4. 建立设备健康档案",
            "  5. 优化预防性维护计划",
            "",
            "=" * 60,
        ])
        
        return "\n".join(content_lines)
    
    def generate_daily_report(
        self,
        monitor_summary: Dict,
        diagnosis_count: int,
        work_order_count: int
    ) -> Dict:
        """Generate daily summary report."""
        report_content = self._generate_daily_report_content(
            monitor_summary,
            diagnosis_count,
            work_order_count
        )
        
        daily_report = {
            "report_type": "日报",
            "timestamp": datetime.utcnow(),
            "title": f"设备监控日报 - {datetime.utcnow().strftime('%Y-%m-%d')}",
            "content": report_content,
            "summary": f"监控{monitor_summary.get('total_devices', 0)}台设备,检测到{monitor_summary.get('total_anomalies', 0)}个异常,生成{work_order_count}个工单",
            "created_by": "System",
        }
        
        logger.info(f"{self.name} generated daily report")
        
        return daily_report
    
    def _generate_daily_report_content(
        self,
        monitor_summary: Dict,
        diagnosis_count: int,
        work_order_count: int
    ) -> str:

        llm = get_llm_client()
        if llm.is_available():
            user_prompt = (
                f"报告日期: {datetime.utcnow().strftime('%Y-%m-%d')}\n\n"
                f"监控设备总数: {monitor_summary.get('total_devices', 0)}台\n"
                f"正常运行: {monitor_summary.get('normal_devices', 0)}台\n"
                f"警告状态: {monitor_summary.get('warning_alerts', 0)}台\n"
                f"严重异常: {monitor_summary.get('critical_alerts', 0)}台\n"
                f"异常总数: {monitor_summary.get('total_anomalies', 0)}个\n"
                f"诊断次数: {diagnosis_count}次\n"
                f"工单数量: {work_order_count}个\n\n"
                f"请生成设备监控日报。"
            )
            content = llm.invoke(SYSTEM_PROMPTS["report_daily"], user_prompt)
            if content:
                return content

        content_lines = [
            "=" * 60,
            "设备监控日报",
            "=" * 60,
            f"报告日期: {datetime.utcnow().strftime('%Y-%m-%d')}",
            "",
            "一、设备运行概况",
            f"  监控设备总数: {monitor_summary.get('total_devices', 0)}台",
            f"  正常运行设备: {monitor_summary.get('normal_devices', 0)}台",
            f"  警告状态设备: {monitor_summary.get('warning_alerts', 0)}台",
            f"  严重异常设备: {monitor_summary.get('critical_alerts', 0)}台",
            "",
            "二、异常检测情况",
            f"  检测到异常总数: {monitor_summary.get('total_anomalies', 0)}个",
            f"  完成故障诊断: {diagnosis_count}次",
            f"  生成维修工单: {work_order_count}个",
            "",
            "三、工作完成情况",
            f"  Agent运行正常",
            f"  数据采集完整",
            f"  报告生成及时",
            "",
            "四、建议与展望",
            "  1. 继续加强设备监控",
            "  2. 及时处理异常告警",
            "  3. 优化维护计划",
            "  4. 提升设备可靠性",
            "",
            "=" * 60,
        ]
        
        return "\n".join(content_lines)
    
    def batch_generate_work_orders(self, maintenance_plans: List[Dict]) -> List[Dict]:
        work_orders = []
        for plan in maintenance_plans:
            if plan.get("maintenance_action") != "继续运行":
                work_order = self.generate_work_order(plan)
                work_orders.append(work_order)
        
        return work_orders
