"""Maintenance strategy planning."""

from typing import Dict, List
from datetime import datetime
from utils.logger import logger
from utils.llm_client import get_llm_client, SYSTEM_PROMPTS
from data.models import MaintenanceAction, AlertLevel, FaultType


class PlannerAgent:

    def __init__(self):
        self.name = "PlannerAgent"
        logger.info(f"{self.name} initialized")

    def plan_maintenance(self, diagnosis_result: Dict) -> Dict:
        """Create maintenance plan based on diagnosis."""
        device_id = diagnosis_result.get("device_id")
        alert_level = diagnosis_result.get("alert_level")
        primary_fault = diagnosis_result.get("primary_fault")
        primary_probability = diagnosis_result.get("primary_probability", 0)

        action, priority = self._determine_action(
            alert_level,
            primary_fault,
            primary_probability
        )

        strategy = self._generate_strategy(
            device_id,
            alert_level,
            primary_fault,
            primary_probability,
            action
        )

        cost_estimate = self._estimate_cost(primary_fault, action)
        time_estimate = self._estimate_time(primary_fault, action)
        
        result = {
            "device_id": device_id,
            "alert_level": alert_level,
            "primary_fault": primary_fault,
            "maintenance_action": action.value,
            "priority": priority,
            "strategy": strategy,
            "estimated_cost": cost_estimate,
            "estimated_time": time_estimate,
            "created_at": datetime.utcnow().isoformat(),
        }
        
        logger.info(
            f"{self.name} planned maintenance for {device_id}: "
            f"Action = {action.value}, Priority = {priority}"
        )
        
        return result
    
    def _determine_action(
        self,
        alert_level: str,
        fault_type: str,
        probability: float
    ) -> tuple:

        if fault_type == FaultType.NORMAL.value or probability <= 0:
            return MaintenanceAction.CONTINUE, "低"

        if alert_level == AlertLevel.CRITICAL.value:
            if fault_type in [FaultType.OVERLOAD.value, FaultType.BEARING_WEAR.value]:
                if probability > 0.7:
                    return MaintenanceAction.STOP_IMMEDIATELY, "紧急"
                else:
                    return MaintenanceAction.INSPECT_24H, "高"
            elif fault_type == FaultType.LEAKAGE.value:
                return MaintenanceAction.STOP_IMMEDIATELY, "紧急"
            else:
                return MaintenanceAction.INSPECT_24H, "高"

        elif alert_level == AlertLevel.WARNING.value:
            if fault_type == FaultType.BEARING_WEAR.value and probability > 0.6:
                return MaintenanceAction.REPLACE_PARTS, "高"
            elif fault_type == FaultType.OVERLOAD.value:
                return MaintenanceAction.REDUCE_LOAD, "中"
            elif fault_type in [FaultType.LUBRICATION_INSUFFICIENT.value, FaultType.COOLING_FAILURE.value]:
                return MaintenanceAction.INSPECT_24H, "中"
            else:
                return MaintenanceAction.REDUCE_LOAD, "中"

        else:
            return MaintenanceAction.CONTINUE, "低"
    
    def _generate_strategy(
        self,
        device_id: str,
        alert_level: str,
        fault_type: str,
        probability: float,
        action: MaintenanceAction
    ) -> str:

        if action == MaintenanceAction.CONTINUE and fault_type == FaultType.NORMAL.value:
            return "未匹配已知故障模式，保持运行并继续观察，不生成维修工单。"

        llm = get_llm_client()
        if llm.is_available():
            user_prompt = (
                f"设备ID: {device_id}\n"
                f"告警级别: {alert_level}\n"
                f"故障类型: {fault_type} (置信度: {probability:.1%})\n"
                f"维修措施: {action.value}\n\n"
                f"请制定详细的维修策略和操作步骤。"
            )
            content = llm.invoke(SYSTEM_PROMPTS["planner"], user_prompt)
            if content:
                return content

        strategy_lines = [
            f"设备: {device_id}",
            f"告警级别: {alert_level}",
            f"故障类型: {fault_type} (置信度: {probability:.1%})",
            f"维修措施: {action.value}",
            "",
            "具体步骤:",
        ]

        if action == MaintenanceAction.STOP_IMMEDIATELY:
            strategy_lines.extend([
                "1. 立即切断设备电源",
                "2. 设置警示标识,禁止操作",
                "3. 通知维修团队紧急响应",
                "4. 准备备用设备(如有)",
                "5. 详细检查故障部件",
                "6. 制定维修方案并执行",
            ])
        
        elif action == MaintenanceAction.INSPECT_24H:
            strategy_lines.extend([
                "1. 在24小时内安排停机检修",
                "2. 提前准备所需备件和工具",
                "3. 通知生产部门调整计划",
                "4. 执行全面设备检查",
                "5. 更换或修复故障部件",
                "6. 测试运行并记录数据",
            ])
        
        elif action == MaintenanceAction.REPLACE_PARTS:
            strategy_lines.extend([
                "1. 确认需要更换的零部件型号",
                "2. 采购或调配备件",
                "3. 安排合适的停机时间窗口",
                "4. 由专业技术人员执行更换",
                "5. 运行测试并校准参数",
                "6. 更新设备维护记录",
            ])
        
        elif action == MaintenanceAction.REDUCE_LOAD:
            strategy_lines.extend([
                "1. 降低设备运行负载至安全范围",
                "2. 持续监控关键参数变化",
                "3. 记录运行数据并分析趋势",
                "4. 安排下次定期检修",
                "5. 评估设备性能衰减情况",
            ])
        
        else:  # CONTINUE
            strategy_lines.extend([
                "1. 保持正常运行",
                "2. 加强日常监控频率",
                "3. 定期检查关键部件",
                "4. 记录设备运行参数",
            ])
        
        return "\n".join(strategy_lines)
    
    def _estimate_cost(self, fault_type: str, action: MaintenanceAction) -> str:
        cost_map = {
            (FaultType.BEARING_WEAR.value, MaintenanceAction.REPLACE_PARTS): "¥8,000 - ¥15,000",
            (FaultType.OVERLOAD.value, MaintenanceAction.STOP_IMMEDIATELY): "¥5,000 - ¥10,000",
            (FaultType.COOLING_FAILURE.value, MaintenanceAction.INSPECT_24H): "¥3,000 - ¥8,000",
            (FaultType.LUBRICATION_INSUFFICIENT.value, MaintenanceAction.INSPECT_24H): "¥1,000 - ¥3,000",
            (FaultType.LEAKAGE.value, MaintenanceAction.STOP_IMMEDIATELY): "¥6,000 - ¥12,000",
        }
        
        return cost_map.get((fault_type, action), "¥2,000 - ¥5,000")
    
    def _estimate_time(self, fault_type: str, action: MaintenanceAction) -> str:
        time_map = {
            MaintenanceAction.STOP_IMMEDIATELY: "4-8小时",
            MaintenanceAction.INSPECT_24H: "2-6小时",
            MaintenanceAction.REPLACE_PARTS: "6-12小时",
            MaintenanceAction.REDUCE_LOAD: "持续监控",
            MaintenanceAction.CONTINUE: "无需维修",
        }
        
        return time_map.get(action, "待评估")
    
    def batch_plan(self, diagnosis_results: List[Dict]) -> List[Dict]:
        plans = []
        for diagnosis_result in diagnosis_results:
            plan = self.plan_maintenance(diagnosis_result)
            plans.append(plan)
        
        return plans
