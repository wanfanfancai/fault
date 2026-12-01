#!/usr/bin/env python3
"""Generate synthetic test data for the system."""

import asyncio
import sys
from datetime import datetime, timedelta
from utils.logger import logger


async def generate_demo_data(days: int = 7, samples_per_day: int = 10):
    logger.info("=" * 60)
    logger.info("Demo Data Generator")
    logger.info("=" * 60)

    from data.database import init_db, async_session_maker
    from data.models import SensorLog, FaultLog, WorkOrder, Report
    from data.sensor_simulator import simulator
    from graph.workflow import DiagnosisWorkflow

    logger.info("\nInitializing database...")
    await init_db()

    workflow = DiagnosisWorkflow()

    total_sensor_logs = 0
    total_fault_logs = 0
    total_work_orders = 0
    total_reports = 0

    logger.info(f"\nGenerating {days} days of data...")
    logger.info(f"Samples per day: {samples_per_day}")
    logger.info(f"Expected records: {days * samples_per_day * len(simulator.devices)}\n")

    async with async_session_maker() as session:
        for day in range(days):
            current_date = datetime.utcnow() - timedelta(days=days-day)

            logger.info(f"Day {day + 1}/{days} ({current_date.strftime('%Y-%m-%d')})...")

            for sample in range(samples_per_day):
                sensor_data_list = simulator.generate_sensor_data()

                for sensor_data in sensor_data_list:
                    sensor_data['timestamp'] = current_date + timedelta(
                        hours=sample * (24 / samples_per_day)
                    )
                    sensor_log = SensorLog(**sensor_data)
                    session.add(sensor_log)
                    total_sensor_logs += 1

                result = await workflow.run(sensor_data_list)

                for diagnosis in result.get("diagnosis_results", []):
                    diagnosis['timestamp'] = current_date + timedelta(
                        hours=sample * (24 / samples_per_day)
                    )
                    fault_log = FaultLog(
                        device_id=diagnosis["device_id"],
                        timestamp=diagnosis["timestamp"],
                        alert_level=diagnosis["alert_level"],
                        fault_type=diagnosis["primary_fault"],
                        probability=diagnosis["primary_probability"],
                        diagnosis_detail=diagnosis["diagnosis_detail"],
                    )
                    session.add(fault_log)
                    total_fault_logs += 1

                for work_order in result.get("work_orders", []):
                    work_order['timestamp'] = current_date + timedelta(
                        hours=sample * (24 / samples_per_day)
                    )
                    wo = WorkOrder(**work_order)
                    session.add(wo)
                    total_work_orders += 1

                if sample == 0:
                    for report in result.get("reports", []):
                        report['timestamp'] = current_date
                        rpt = Report(**report)
                        session.add(rpt)
                        total_reports += 1

                if sample % 5 == 0:
                    await session.commit()

            await session.commit()
            logger.info(f"  [OK] Day {day + 1} complete")

    logger.info("\n" + "=" * 60)
    logger.info("Generation complete")
    logger.info("=" * 60)
    logger.info(f"\nStats:")
    logger.info(f"  Sensor records: {total_sensor_logs}")
    logger.info(f"  Fault diagnoses: {total_fault_logs}")
    logger.info(f"  Work orders: {total_work_orders}")
    logger.info(f"  Reports: {total_reports}")
    logger.info(f"\nDatabase: data/industrial_fault.db")
    logger.info("=" * 60)


async def clear_database():
    logger.info("=" * 60)
    logger.info("Clear Database")
    logger.info("=" * 60)

    from data.database import init_db, async_session_maker
    from data.models import SensorLog, FaultLog, WorkOrder, Report
    from sqlalchemy import delete

    await init_db()

    async with async_session_maker() as session:
        await session.execute(delete(Report))
        await session.execute(delete(WorkOrder))
        await session.execute(delete(FaultLog))
        await session.execute(delete(SensorLog))
        await session.commit()

    logger.info("[OK] Database cleared")
    logger.info("=" * 60)


async def show_statistics():
    logger.info("=" * 60)
    logger.info("Database Statistics")
    logger.info("=" * 60)

    from data.database import async_session_maker
    from data.models import SensorLog, FaultLog, WorkOrder, Report
    from sqlalchemy import select, func, distinct

    async with async_session_maker() as session:
        result = await session.execute(select(func.count(SensorLog.id)))
        sensor_count = result.scalar()

        result = await session.execute(
            select(func.count(distinct(SensorLog.device_id)))
        )
        device_count = result.scalar()

        result = await session.execute(select(func.count(FaultLog.id)))
        fault_count = result.scalar()

        result = await session.execute(select(func.count(WorkOrder.id)))
        order_count = result.scalar()

        result = await session.execute(
            select(
                WorkOrder.status,
                func.count(WorkOrder.id)
            ).group_by(WorkOrder.status)
        )
        order_by_status = dict(result.all())

        result = await session.execute(select(func.count(Report.id)))
        report_count = result.scalar()

        result = await session.execute(
            select(
                func.min(SensorLog.timestamp),
                func.max(SensorLog.timestamp)
            )
        )
        time_range = result.first()

        logger.info(f"\n-- Overview --")
        logger.info(f"  Sensor records: {sensor_count:,}")
        logger.info(f"  Devices: {device_count}")
        logger.info(f"  Faults: {fault_count:,}")
        logger.info(f"  Work orders: {order_count:,}")
        logger.info(f"  Reports: {report_count:,}")

        if time_range[0] and time_range[1]:
            logger.info(f"\n-- Time Range --")
            logger.info(f"  Start: {time_range[0].strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"  End: {time_range[1].strftime('%Y-%m-%d %H:%M:%S')}")
            days = (time_range[1] - time_range[0]).days + 1
            logger.info(f"  Span: {days} days")

        if order_by_status:
            logger.info(f"\n-- Order Status --")
            for status, count in order_by_status.items():
                logger.info(f"  {status}: {count}")

        result = await session.execute(
            select(
                FaultLog.fault_type,
                func.count(FaultLog.id)
            ).group_by(FaultLog.fault_type).limit(10)
        )
        fault_types = result.all()

        if fault_types:
            logger.info(f"\n-- Top Fault Types --")
            for fault_type, count in fault_types:
                logger.info(f"  {fault_type}: {count}")

        logger.info("\n" + "=" * 60)


async def main():
    print("Demo Data Generator")

    import sys

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "generate":
            days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
            samples = int(sys.argv[3]) if len(sys.argv) > 3 else 10

            logger.info(f"Params: {days} days, {samples} samples/day\n")
            await generate_demo_data(days, samples)
            await show_statistics()

        elif command == "clear":
            confirm = input("[WARN] Delete all data? (yes/no): ")
            if confirm.lower() == "yes":
                await clear_database()
            else:
                logger.info("Cancelled")

        elif command == "stats":
            await show_statistics()

        else:
            logger.error(f"Unknown command: {command}")
            logger.info("Available: generate, clear, stats")
            return 1
    else:
        logger.info("Running default: generate 7 days of data\n")
        await generate_demo_data(days=7, samples_per_day=10)
        await show_statistics()

        logger.info("""
Usage:
  python generate_demo_data.py generate [days] [samples_per_day]
  python generate_demo_data.py clear
  python generate_demo_data.py stats

Example:
  python generate_demo_data.py generate 30 20   # 30 days, 20 samples/day
        """)

    return 0


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.info("\n\nCancelled")
        sys.exit(0)
    except Exception as e:
        logger.error(f"\n[FAIL] Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
