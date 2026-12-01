"""Test cases for agent modules."""

import pytest
from agents import MonitorAgent, DiagnoseAgent, PlannerAgent, ReportAgent
from data.models import AlertLevel


class TestMonitorAgent:
    """Test MonitorAgent functionality."""
    
    def test_monitor_normal_data(self):
        """Test monitoring with normal sensor data."""
        agent = MonitorAgent()
        
        sensor_data = {
            "device_id": "TEST-001",
            "device_type": "电机",
            "temperature": 70.0,
            "vibration": 3.0,
            "current": 120.0,
            "pressure": 5.0,
        }
        
        result = agent.analyze_sensor_data(sensor_data)
        
        assert result["device_id"] == "TEST-001"
        assert result["alert_level"] == AlertLevel.NORMAL.value
        assert result["anomaly_count"] == 0
        assert not result["requires_diagnosis"]
    
    def test_monitor_critical_temperature(self):
        """Test monitoring with critical temperature."""
        agent = MonitorAgent()
        
        sensor_data = {
            "device_id": "TEST-002",
            "device_type": "电机",
            "temperature": 105.0,
            "vibration": 3.0,
            "current": 120.0,
            "pressure": 5.0,
        }
        
        result = agent.analyze_sensor_data(sensor_data)
        
        assert result["alert_level"] == AlertLevel.CRITICAL.value
        assert result["anomaly_count"] > 0
        assert result["requires_diagnosis"]
    
    def test_monitor_warning_vibration(self):
        """Test monitoring with warning vibration."""
        agent = MonitorAgent()
        
        sensor_data = {
            "device_id": "TEST-003",
            "device_type": "风机",
            "temperature": 70.0,
            "vibration": 6.0,
            "current": 120.0,
            "pressure": 5.0,
        }
        
        result = agent.analyze_sensor_data(sensor_data)
        
        assert result["alert_level"] == AlertLevel.WARNING.value
        assert result["requires_diagnosis"]
    
    def test_monitor_batch_analyze(self):
        """Test batch analysis."""
        agent = MonitorAgent()
        
        sensor_data_list = [
            {"device_id": "TEST-001", "device_type": "电机", "temperature": 70, "vibration": 3, "current": 120, "pressure": 5},
            {"device_id": "TEST-002", "device_type": "风机", "temperature": 105, "vibration": 3, "current": 120, "pressure": 5},
        ]
        
        results = agent.batch_analyze(sensor_data_list)
        
        assert len(results) == 2
        assert results[0]["alert_level"] == AlertLevel.NORMAL.value
        assert results[1]["alert_level"] == AlertLevel.CRITICAL.value


class TestDiagnoseAgent:
    """Test DiagnoseAgent functionality."""
    
    def test_diagnose_bearing_wear(self):
        """Test diagnosis of bearing wear."""
        agent = DiagnoseAgent()
        
        sensor_data = {
            "device_id": "TEST-001",
            "temperature": 85.0,
            "vibration": 7.0,
            "current": 130.0,
            "pressure": 5.0,
        }
        
        monitor_result = {
            "alert_level": AlertLevel.CRITICAL.value,
            "requires_diagnosis": True,
        }
        
        result = agent.diagnose(sensor_data, monitor_result)
        
        assert result["device_id"] == "TEST-001"
        assert result["primary_fault"] is not None
        assert result["primary_probability"] > 0
        assert "diagnosis_detail" in result
    
    def test_diagnose_overload(self):
        """Test diagnosis of overload."""
        agent = DiagnoseAgent()
        
        sensor_data = {
            "device_id": "TEST-002",
            "temperature": 95.0,
            "vibration": 5.0,
            "current": 210.0,
            "pressure": 5.0,
        }
        
        monitor_result = {
            "alert_level": AlertLevel.CRITICAL.value,
            "requires_diagnosis": True,
        }
        
        result = agent.diagnose(sensor_data, monitor_result)
        
        assert result["primary_probability"] > 0.3

    def test_diagnose_without_matching_fault_does_not_invent_one(self):
        """A reading outside the rule bands must not become a named fault."""
        agent = DiagnoseAgent()
        sensor_data = {
            "device_id": "TEST-003",
            "temperature": 70.0,
            "vibration": 3.0,
            "current": 120.0,
            "pressure": 5.0,
        }
        monitor_result = {"alert_level": AlertLevel.WARNING.value, "requires_diagnosis": True}

        result = agent.diagnose(sensor_data, monitor_result)

        assert result["primary_fault"] == "正常"
        assert result["primary_probability"] == 0.0


class TestPlannerAgent:
    """Test PlannerAgent functionality."""
    
    def test_plan_critical_fault(self):
        """Test planning for critical fault."""
        agent = PlannerAgent()
        
        diagnosis_result = {
            "device_id": "TEST-001",
            "alert_level": AlertLevel.CRITICAL.value,
            "primary_fault": "轴承磨损",
            "primary_probability": 0.8,
        }
        
        result = agent.plan_maintenance(diagnosis_result)
        
        assert result["device_id"] == "TEST-001"
        assert result["maintenance_action"] is not None
        assert result["priority"] in ["紧急", "高", "中", "低"]
        assert "strategy" in result
        assert "estimated_cost" in result
        assert "estimated_time" in result
    
    def test_plan_warning_fault(self):
        """Test planning for warning fault."""
        agent = PlannerAgent()
        
        diagnosis_result = {
            "device_id": "TEST-002",
            "alert_level": AlertLevel.WARNING.value,
            "primary_fault": "润滑不足",
            "primary_probability": 0.6,
        }
        
        result = agent.plan_maintenance(diagnosis_result)
        
        assert result["priority"] in ["高", "中", "低"]


class TestReportAgent:
    """Test ReportAgent functionality."""
    
    def test_generate_work_order(self):
        """Test work order generation."""
        agent = ReportAgent()
        
        maintenance_plan = {
            "device_id": "TEST-001",
            "alert_level": AlertLevel.CRITICAL.value,
            "primary_fault": "轴承磨损",
            "maintenance_action": "立即停机",
            "priority": "紧急",
            "strategy": "Test strategy",
            "estimated_cost": "¥10,000",
            "estimated_time": "4-8小时",
        }
        
        result = agent.generate_work_order(maintenance_plan)
        
        assert "order_number" in result
        assert result["device_id"] == "TEST-001"
        assert result["fault_type"] == "轴承磨损"
        assert result["priority"] == "紧急"
        assert result["status"] == "待处理"
        assert "assigned_to" in result
    
    def test_generate_risk_report(self):
        """Test risk report generation."""
        agent = ReportAgent()
        
        diagnosis_results = [
            {
                "device_id": "TEST-001",
                "alert_level": "严重",
                "primary_fault": "轴承磨损",
                "primary_probability": 0.8,
            },
            {
                "device_id": "TEST-002",
                "alert_level": "警告",
                "primary_fault": "润滑不足",
                "primary_probability": 0.6,
            },
        ]
        
        result = agent.generate_risk_report(diagnosis_results)
        
        assert result["report_type"] == "风险报告"
        assert "title" in result
        assert "content" in result
        assert "summary" in result
    
    def test_generate_daily_report(self):
        """Test daily report generation."""
        agent = ReportAgent()
        
        monitor_summary = {
            "total_devices": 6,
            "critical_alerts": 1,
            "warning_alerts": 2,
            "normal_devices": 3,
            "total_anomalies": 5,
        }
        
        result = agent.generate_daily_report(monitor_summary, 3, 2)
        
        assert result["report_type"] == "日报"
        assert "title" in result
        assert "content" in result
        assert "summary" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
