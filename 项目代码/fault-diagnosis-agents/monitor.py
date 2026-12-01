#!/usr/bin/env python3
"""Service health monitor for API and database."""

import asyncio
import time
import requests
from datetime import datetime
from utils.logger import logger


def check_api_health(base_url: str = "http://localhost:8000") -> dict:
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        if response.status_code == 200:
            return {
                "status": "healthy",
                "data": response.json(),
                "response_time": response.elapsed.total_seconds()
            }
        else:
            return {
                "status": "unhealthy",
                "error": f"HTTP {response.status_code}"
            }
    except Exception as e:
        return {
            "status": "unreachable",
            "error": str(e)
        }


def check_frontend(base_url: str = "http://localhost:5173") -> dict:
    try:
        response = requests.get(base_url, timeout=5)
        if response.status_code == 200:
            return {
                "status": "healthy",
                "response_time": response.elapsed.total_seconds()
            }
        else:
            return {
                "status": "unhealthy",
                "error": f"HTTP {response.status_code}"
            }
    except Exception as e:
        return {
            "status": "unreachable",
            "error": str(e)
        }


async def check_database() -> dict:
    try:
        from data.database import async_session_maker
        from data.models import SensorLog
        from sqlalchemy import select, func

        async with async_session_maker() as session:
            result = await session.execute(select(func.count(SensorLog.id)))
            count = result.scalar()

            return {
                "status": "healthy",
                "record_count": count
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


def get_system_info() -> dict:
    import platform
    import psutil

    return {
        "platform": platform.system(),
        "python_version": platform.python_version(),
        "cpu_percent": psutil.cpu_percent(interval=1),
        "memory_percent": psutil.virtual_memory().percent,
        "disk_percent": psutil.disk_usage('/').percent
    }


async def monitor_once():
    logger.info("=" * 60)
    logger.info(f"System Monitor - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    logger.info("\n--- API ---")
    api_status = check_api_health()
    if api_status["status"] == "healthy":
        logger.info(f"  [OK] Status: healthy")
        logger.info(f"  Response time: {api_status['response_time']:.3f}s")
        logger.info(f"  Version: {api_status['data'].get('version', 'N/A')}")
    else:
        logger.error(f"  [FAIL] Status: {api_status['status']}")
        logger.error(f"  Error: {api_status.get('error', 'Unknown')}")

    logger.info("\n--- Frontend ---")
    frontend_status = check_frontend()
    if frontend_status["status"] == "healthy":
        logger.info(f"  [OK] Status: healthy")
        logger.info(f"  Response time: {frontend_status['response_time']:.3f}s")
    else:
        logger.error(f"  [FAIL] Status: {frontend_status['status']}")
        if "error" in frontend_status:
            logger.error(f"  Error: {frontend_status['error']}")

    logger.info("\n--- Database ---")
    db_status = await check_database()
    if db_status["status"] == "healthy":
        logger.info(f"  [OK] Status: healthy")
        logger.info(f"  Records: {db_status['record_count']:,}")
    else:
        logger.error(f"  [FAIL] Status: {db_status['status']}")
        logger.error(f"  Error: {db_status.get('error', 'Unknown')}")

    logger.info("\n--- System Resources ---")
    try:
        sys_info = get_system_info()
        logger.info(f"  Platform: {sys_info['platform']}")
        logger.info(f"  Python: {sys_info['python_version']}")
        logger.info(f"  CPU: {sys_info['cpu_percent']:.1f}%")
        logger.info(f"  Memory: {sys_info['memory_percent']:.1f}%")
        logger.info(f"  Disk: {sys_info['disk_percent']:.1f}%")
    except Exception as e:
        logger.warning(f"  [WARN] Cannot get system info: {e}")

    logger.info("\n" + "=" * 60)

    all_healthy = (
        api_status["status"] == "healthy" and
        frontend_status["status"] == "healthy" and
        db_status["status"] == "healthy"
    )

    return all_healthy


async def monitor_continuous(interval: int = 60):
    logger.info("=" * 60)
    logger.info("Continuous monitoring started")
    logger.info(f"Interval: {interval}s")
    logger.info("Press Ctrl+C to stop")
    logger.info("=" * 60)

    try:
        while True:
            await monitor_once()
            logger.info(f"\nWaiting {interval}s...")
            await asyncio.sleep(interval)
    except KeyboardInterrupt:
        logger.info("\n\nMonitoring stopped")


async def main():
    import sys

    print("System Monitor")

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "once":
            success = await monitor_once()
            return 0 if success else 1

        elif command == "watch":
            interval = int(sys.argv[2]) if len(sys.argv) > 2 else 60
            await monitor_continuous(interval)
            return 0

        else:
            logger.error(f"Unknown command: {command}")
            logger.info("Available: once, watch")
            return 1
    else:
        success = await monitor_once()

        logger.info("""
Usage:
  python monitor.py once              # single check
  python monitor.py watch [interval]  # continuous monitoring

Example:
  python monitor.py watch 30          # check every 30s
        """)

        return 0 if success else 1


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
