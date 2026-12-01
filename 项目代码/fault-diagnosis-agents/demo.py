"""Demo script to showcase the multi-agent diagnosis workflow."""

import asyncio
from data.sensor_simulator import simulator
from graph.workflow import DiagnosisWorkflow
from utils.logger import logger


async def main():
    """Run diagnosis workflow demo."""
    
    logger.info("=" * 60)
    logger.info("工业设备多Agent故障诊断系统 - 演示")
    logger.info("=" * 60)
    
    # Initialize workflow
    logger.info("Initializing workflow...")
    workflow = DiagnosisWorkflow()
    
    # Generate sensor data
    logger.info("\n1. Generating sensor data...")
    sensor_data_list = simulator.generate_sensor_data()
    
    logger.info(f"Generated data for {len(sensor_data_list)} devices:")
    for data in sensor_data_list:
        logger.info(
            f"  - {data['device_id']} ({data['device_type']}): "
            f"Temp={data['temperature']:.1f}°C, "
            f"Vibration={data['vibration']:.2f}mm/s, "
            f"Current={data['current']:.1f}A, "
            f"Pressure={data['pressure']:.2f}MPa"
        )
    
    # Run workflow
    logger.info("\n2. Running multi-agent diagnosis workflow...")
    result = await workflow.run(sensor_data_list)
    
    # Display results
    logger.info("\n3. Workflow Results:")
    logger.info("=" * 60)
    
    # Monitor summary
    monitor_summary = result.get("monitor_summary", {})
    logger.info("\n[Monitor Summary]")
    logger.info(f"  Total Devices: {monitor_summary.get('total_devices', 0)}")
    logger.info(f"  Critical Alerts: {monitor_summary.get('critical_alerts', 0)}")
    logger.info(f"  Warning Alerts: {monitor_summary.get('warning_alerts', 0)}")
    logger.info(f"  Normal Devices: {monitor_summary.get('normal_devices', 0)}")
    logger.info(f"  Total Anomalies: {monitor_summary.get('total_anomalies', 0)}")
    
    # Diagnosis results
    diagnosis_results = result.get("diagnosis_results", [])
    logger.info(f"\n[Diagnosis Results] ({len(diagnosis_results)} faults):")
    for diag in diagnosis_results:
        logger.info(
            f"\n  Device: {diag['device_id']}"
        )
        logger.info(f"  Alert Level: {diag['alert_level']}")
        logger.info(f"  Primary Fault: {diag['primary_fault']}")
        logger.info(f"  Probability: {diag['primary_probability']:.1%}")
    
    # Maintenance plans
    maintenance_plans = result.get("maintenance_plans", [])
    logger.info(f"\n[Maintenance Plans] ({len(maintenance_plans)} plans):")
    for plan in maintenance_plans:
        logger.info(
            f"\n  Device: {plan['device_id']}"
        )
        logger.info(f"  Action: {plan['maintenance_action']}")
        logger.info(f"  Priority: {plan['priority']}")
        logger.info(f"  Estimated Cost: {plan['estimated_cost']}")
        logger.info(f"  Estimated Time: {plan['estimated_time']}")
    
    # Work orders
    work_orders = result.get("work_orders", [])
    logger.info(f"\n[Work Orders] ({len(work_orders)} orders):")
    for order in work_orders:
        logger.info(
            f"\n  Order Number: {order['order_number']}"
        )
        logger.info(f"  Device: {order['device_id']}")
        logger.info(f"  Fault Type: {order['fault_type']}")
        logger.info(f"  Priority: {order['priority']}")
        logger.info(f"  Assigned To: {order['assigned_to']}")
    
    # Reports
    reports = result.get("reports", [])
    logger.info(f"\n[Reports] ({len(reports)} reports):")
    for report in reports:
        logger.info(
            f"\n  Title: {report['title']}"
        )
        logger.info(f"  Type: {report['report_type']}")
        logger.info(f"  Summary: {report['summary']}")
    
    # Check for errors
    if result.get("error"):
        logger.error(f"\n[ERROR] Workflow Error: {result['error']}")
    else:
        logger.info("\n[OK] Workflow completed successfully!")
    
    logger.info("\n" + "=" * 60)
    logger.info("Demo completed!")
    logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
