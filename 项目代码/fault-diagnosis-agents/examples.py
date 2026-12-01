#!/usr/bin/env python3
"""End-to-end usage examples for the diagnosis system."""

import asyncio
import sys
from datetime import datetime
from utils.logger import logger


async def example_1_basic_workflow():
    logger.info("\n" + "=" * 60)
    logger.info("[1] Basic diagnosis workflow")
    logger.info("=" * 60)

    from data.sensor_simulator import simulator
    from graph.workflow import DiagnosisWorkflow

    logger.info("\nStep 1: Generating sensor data")
    sensor_data_list = simulator.generate_sensor_data()

    for data in sensor_data_list:
        logger.info(
            f"  {data['device_id']}: "
            f"temp={data['temperature']:.1f}C, "
            f"vib={data['vibration']:.2f}mm/s, "
            f"curr={data['current']:.1f}A, "
            f"pres={data['pressure']:.2f}MPa"
        )

    logger.info("\nStep 2: Running multi-agent workflow")
    workflow = DiagnosisWorkflow()
    result = await workflow.run(sensor_data_list)

    logger.info("\nStep 3: Results")
    monitor_summary = result.get("monitor_summary", {})
    logger.info(f"  Devices monitored: {monitor_summary.get('total_devices', 0)}")
    logger.info(f"  Critical alerts: {monitor_summary.get('critical_alerts', 0)}")
    logger.info(f"  Warning alerts: {monitor_summary.get('warning_alerts', 0)}")

    diagnosis_results = result.get("diagnosis_results", [])
    logger.info(f"  Faults diagnosed: {len(diagnosis_results)}")

    work_orders = result.get("work_orders", [])
    logger.info(f"  Work orders: {len(work_orders)}")

    return result


async def example_2_individual_agents():
    logger.info("\n" + "=" * 60)
    logger.info("[2] Individual agent usage")
    logger.info("=" * 60)

    from agents import MonitorAgent, DiagnoseAgent, PlannerAgent, ReportAgent
    from data.sensor_simulator import simulator

    sensor_data_list = simulator.generate_sensor_data()
    test_data = sensor_data_list[0]

    logger.info("\n-- MonitorAgent --")
    monitor_agent = MonitorAgent()
    monitor_result = monitor_agent.analyze_sensor_data(test_data)
    logger.info(f"  Device: {monitor_result['device_id']}")
    logger.info(f"  Alert level: {monitor_result['alert_level']}")
    logger.info(f"  Anomalies: {monitor_result['anomaly_count']}")

    if monitor_result['requires_diagnosis']:
        logger.info("\n-- DiagnoseAgent --")
        diagnose_agent = DiagnoseAgent()
        diagnosis = diagnose_agent.diagnose(test_data, monitor_result)
        logger.info(f"  Primary fault: {diagnosis['primary_fault']}")
        logger.info(f"  Confidence: {diagnosis['primary_probability']:.1%}")

        logger.info("\n-- PlannerAgent --")
        planner_agent = PlannerAgent()
        plan = planner_agent.plan_maintenance(diagnosis)
        logger.info(f"  Action: {plan['maintenance_action']}")
        logger.info(f"  Priority: {plan['priority']}")
        logger.info(f"  Est. cost: {plan['estimated_cost']}")
        logger.info(f"  Est. time: {plan['estimated_time']}")

        logger.info("\n-- ReportAgent --")
        report_agent = ReportAgent()
        work_order = report_agent.generate_work_order(plan)
        logger.info(f"  Order #: {work_order['order_number']}")
        logger.info(f"  Assigned to: {work_order['assigned_to']}")
    else:
        logger.info("\nDevice status normal, no diagnosis needed")


async def example_3_database_operations():
    logger.info("\n" + "=" * 60)
    logger.info("[3] Database operations")
    logger.info("=" * 60)

    from data.database import init_db, async_session_maker
    from data.models import SensorLog, FaultLog, WorkOrder, Report
    from sqlalchemy import select, func

    logger.info("\nInitializing database...")
    await init_db()
    logger.info("OK - database initialized")

    async with async_session_maker() as session:
        result = await session.execute(select(func.count(SensorLog.id)))
        sensor_count = result.scalar()
        logger.info(f"\nSensor logs: {sensor_count}")

        result = await session.execute(select(func.count(FaultLog.id)))
        fault_count = result.scalar()
        logger.info(f"Fault logs: {fault_count}")

        result = await session.execute(select(func.count(WorkOrder.id)))
        order_count = result.scalar()
        logger.info(f"Work orders: {order_count}")

        result = await session.execute(select(func.count(Report.id)))
        report_count = result.scalar()
        logger.info(f"Reports: {report_count}")

        if sensor_count > 0:
            logger.info("\nLast 5 sensor logs:")
            result = await session.execute(
                select(SensorLog).order_by(SensorLog.timestamp.desc()).limit(5)
            )
            logs = result.scalars().all()
            for log in logs:
                logger.info(
                    f"  {log.device_id}: temp={log.temperature:.1f}C, "
                    f"alert={log.alert_level}"
                )


async def example_4_custom_scenario():
    logger.info("\n" + "=" * 60)
    logger.info("[4] Custom fault scenarios")
    logger.info("=" * 60)

    from agents import MonitorAgent, DiagnoseAgent, PlannerAgent

    monitor_agent = MonitorAgent()
    diagnose_agent = DiagnoseAgent()
    planner_agent = PlannerAgent()

    scenarios = [
        ("Bearing wear", {
            "device_id": "TEST-MOTOR-001",
            "device_type": "motor",
            "temperature": 85.0,
            "vibration": 7.5,
            "current": 130.0,
            "pressure": 5.0,
        }),
        ("Overload", {
            "device_id": "TEST-MOTOR-002",
            "device_type": "motor",
            "temperature": 95.0,
            "vibration": 4.5,
            "current": 210.0,
            "pressure": 5.0,
        }),
        ("Leakage", {
            "device_id": "TEST-PUMP-001",
            "device_type": "pump",
            "temperature": 70.0,
            "vibration": 3.5,
            "current": 120.0,
            "pressure": 1.8,
        }),
    ]

    for name, data in scenarios:
        logger.info(f"\nScenario: {name}")
        monitor_result = monitor_agent.analyze_sensor_data(data)
        logger.info(f"  Alert: {monitor_result['alert_level']}")

        if monitor_result['requires_diagnosis']:
            diagnosis = diagnose_agent.diagnose(data, monitor_result)
            logger.info(f"  Fault: {diagnosis['primary_fault']} ({diagnosis['primary_probability']:.1%})")
            plan = planner_agent.plan_maintenance(diagnosis)
            logger.info(f"  Action: {plan['maintenance_action']}")


async def example_5_batch_processing():
    logger.info("\n" + "=" * 60)
    logger.info("[5] Batch processing")
    logger.info("=" * 60)

    from data.sensor_simulator import simulator
    from agents import MonitorAgent, DiagnoseAgent

    logger.info("\nGenerating 3 sample rounds...")
    all_data = []
    for i in range(3):
        data = simulator.generate_sensor_data()
        all_data.extend(data)
        logger.info(f"  Round {i+1}: {len(data)} devices")

    logger.info(f"\nTotal: {len(all_data)} sensor records")

    logger.info("\nBatch monitoring...")
    monitor_agent = MonitorAgent()
    monitor_results = monitor_agent.batch_analyze(all_data)

    summary = monitor_agent.get_summary(monitor_results)
    logger.info(f"  Total devices: {summary['total_devices']}")
    logger.info(f"  Critical: {summary['critical_alerts']}")
    logger.info(f"  Warnings: {summary['warning_alerts']}")
    logger.info(f"  Normal: {summary['normal_devices']}")

    diagnose_agent = DiagnoseAgent()
    diagnosis_results = diagnose_agent.batch_diagnose(all_data, monitor_results)

    if diagnosis_results:
        logger.info(f"\nDiagnosed {len(diagnosis_results)} faults:")
        fault_types = {}
        for diag in diagnosis_results:
            fault = diag['primary_fault']
            fault_types[fault] = fault_types.get(fault, 0) + 1

        for fault, count in fault_types.items():
            logger.info(f"  {fault}: {count}")


async def main():
    print("Industrial Fault Diagnosis System - Usage Examples")

    try:
        await example_1_basic_workflow()
        await example_2_individual_agents()
        await example_3_database_operations()
        await example_4_custom_scenario()
        await example_5_batch_processing()

        logger.info("\n" + "=" * 60)
        logger.info("All examples completed")
        logger.info("=" * 60)

        return 0

    except Exception as e:
        logger.error(f"[FAIL] Example error: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
