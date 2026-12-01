"""Real-time device status monitoring."""

from typing import Dict, List, Optional
from utils.config import settings
from utils.logger import logger
from utils.llm_client import get_llm_client, SYSTEM_PROMPTS
from data.models import AlertLevel


class MonitorAgent:
    def __init__(self):
        self.name = "MonitorAgent"
        logger.info(f"{self.name} initialized")

    def analyze_sensor_data(self, sensor_data: Dict) -> Dict:
        """Analyze sensor readings and classify alert level."""
        device_id = sensor_data.get("device_id")
        temperature = sensor_data.get("temperature", 0)
        vibration = sensor_data.get("vibration", 0)
        current = sensor_data.get("current", 0)
        pressure = sensor_data.get("pressure", 0)
        
        anomalies = []
        alert_level = AlertLevel.NORMAL
        
        if temperature >= settings.temp_critical:
            anomalies.append({
                "parameter": "温度",
                "value": temperature,
                "threshold": settings.temp_critical,
                "severity": "严重"
            })
            alert_level = AlertLevel.CRITICAL
        elif temperature >= settings.temp_warning:
            anomalies.append({
                "parameter": "温度",
                "value": temperature,
                "threshold": settings.temp_warning,
                "severity": "警告"
            })
            if alert_level != AlertLevel.CRITICAL:
                alert_level = AlertLevel.WARNING
        
        if vibration >= settings.vibration_critical:
            anomalies.append({
                "parameter": "振动",
                "value": vibration,
                "threshold": settings.vibration_critical,
                "severity": "严重"
            })
            alert_level = AlertLevel.CRITICAL
        elif vibration >= settings.vibration_warning:
            anomalies.append({
                "parameter": "振动",
                "value": vibration,
                "threshold": settings.vibration_warning,
                "severity": "警告"
            })
            if alert_level != AlertLevel.CRITICAL:
                alert_level = AlertLevel.WARNING
        
        if current >= settings.current_critical:
            anomalies.append({
                "parameter": "电流",
                "value": current,
                "threshold": settings.current_critical,
                "severity": "严重"
            })
            alert_level = AlertLevel.CRITICAL
        elif current >= settings.current_warning:
            anomalies.append({
                "parameter": "电流",
                "value": current,
                "threshold": settings.current_warning,
                "severity": "警告"
            })
            if alert_level != AlertLevel.CRITICAL:
                alert_level = AlertLevel.WARNING
        
        if pressure <= settings.pressure_critical:
            anomalies.append({
                "parameter": "压力",
                "value": pressure,
                "threshold": settings.pressure_critical,
                "severity": "严重"
            })
            alert_level = AlertLevel.CRITICAL
        elif pressure <= settings.pressure_warning:
            anomalies.append({
                "parameter": "压力",
                "value": pressure,
                "threshold": settings.pressure_warning,
                "severity": "警告"
            })
            if alert_level != AlertLevel.CRITICAL:
                alert_level = AlertLevel.WARNING
        
        anomaly_description = self._generate_anomaly_description(
            device_id, sensor_data, anomalies, alert_level
        )

        result = {
            "device_id": device_id,
            "alert_level": alert_level.value,
            "anomaly_count": len(anomalies),
            "anomalies": anomalies,
            "requires_diagnosis": len(anomalies) > 0,
            "anomaly_description": anomaly_description,
        }
        
        if anomalies:
            logger.warning(
                f"{self.name} detected {len(anomalies)} anomalies for {device_id} - "
                f"Alert Level: {alert_level.value}"
            )
        
        return result
    
    def _generate_anomaly_description(
        self,
        device_id: str,
        sensor_data: Dict,
        anomalies: List[Dict],
        alert_level: AlertLevel,
    ) -> Optional[str]:
        if not anomalies:
            return None

        llm = get_llm_client()
        if not llm.is_available():
            return None

        anomaly_details = "\n".join(
            f"  - {a['parameter']}: 当前值={a['value']}, "
            f"阈值={a['threshold']}, 严重程度={a['severity']}"
            for a in anomalies
        )
        user_prompt = (
            f"设备ID: {device_id}\n"
            f"告警级别: {alert_level.value}\n"
            f"温度: {sensor_data.get('temperature', 0):.1f}°C\n"
            f"振动: {sensor_data.get('vibration', 0):.2f} mm/s\n"
            f"电流: {sensor_data.get('current', 0):.1f} A\n"
            f"压力: {sensor_data.get('pressure', 0):.2f} MPa\n\n"
            f"异常详情:\n{anomaly_details}\n\n"
            f"请生成异常描述和初步分析。"
        )
        return llm.invoke(SYSTEM_PROMPTS["monitor"], user_prompt)

    def batch_analyze(self, sensor_data_list: List[Dict]) -> List[Dict]:
        results = []
        for sensor_data in sensor_data_list:
            result = self.analyze_sensor_data(sensor_data)
            results.append(result)
        
        return results
    
    def get_summary(self, analysis_results: List[Dict]) -> Dict:
        total_devices = len(analysis_results)
        critical_count = sum(1 for r in analysis_results if r["alert_level"] == AlertLevel.CRITICAL.value)
        warning_count = sum(1 for r in analysis_results if r["alert_level"] == AlertLevel.WARNING.value)
        normal_count = sum(1 for r in analysis_results if r["alert_level"] == AlertLevel.NORMAL.value)
        
        return {
            "total_devices": total_devices,
            "critical_alerts": critical_count,
            "warning_alerts": warning_count,
            "normal_devices": normal_count,
            "total_anomalies": sum(r["anomaly_count"] for r in analysis_results),
        }
