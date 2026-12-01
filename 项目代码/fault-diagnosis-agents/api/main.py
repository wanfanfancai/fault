"""FastAPI application for the fault diagnosis system."""

import json

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import List, Optional
from datetime import date, datetime, timedelta

from business.impact import build_line_status
from business.operations import (
    OPEN_QUALITY,
    acknowledge_escalation,
    annotate_escalation,
    apply_spares,
    attach_line_loss,
    build_handover,
    build_workflow_trace,
    calibration_schedule,
    confirm_retest,
    describe_sensor_anomalies,
    handover_record,
    report_output,
    complete_work,
    confirm_spindle_tool,
    device_calibration,
    overlay_release,
    receive_spare,
    record_quality_result,
    refresh_first_piece,
    renew_calibration,
    return_reservation,
    sync_line_losses,
)
from data import (
    init_db,
    get_db,
    SensorLog,
    FaultLog,
    WorkOrder,
    Report,
    QualityAlert,
    EnergyRecord,
    SparePart,
    DeviceMeter,
    DeviceRecovery,
    SensorCalibration,
    LineLoss,
    ShiftHandover,
    WorkflowRun,
    ProductionBatch,
)
from data.database import async_session_maker
from data.models import utc_iso
from data.plant import METER_SEEDS, PRODUCTION_ORDERS, SPARE_SEEDS, device_by_id
from data.sensor_simulator import simulator
from graph import DiagnosisWorkflow
from utils.logger import logger
from utils.config import settings

app = FastAPI(
    title="Industrial Fault Diagnosis System",
    description="Multi-Agent Fault Diagnosis and Decision System for Industrial Equipment",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

workflow = DiagnosisWorkflow()

WORK_ORDER_TRANSITIONS = {
    "待处理": {"进行中", "已取消"},
    "进行中": {"已完成", "已取消"},
}


class WorkOrderStatusBody(BaseModel):
    status: Optional[str] = None
    check: Optional[str] = None
    arrive: bool = False
    ack: bool = False


class HandoverConfirmBody(BaseModel):
    confirmer: Optional[str] = None


class OutputBody(BaseModel):
    pieces: int


class QualityResultBody(BaseModel):
    result: str


ORDER_FIELDS = (
    "order_number", "device_id", "timestamp", "fault_type", "maintenance_action",
    "priority", "status", "description", "assigned_to", "order_kind", "escalation",
    "spare_note", "check_stage", "part_name", "resume_action", "repeat_note",
    "acknowledged",
)
QUALITY_FIELDS = (
    "timestamp", "production_order", "product", "quantity", "line_id", "line_name",
    "alert_level", "action", "detail", "status", "cause_devices", "inspection_items",
    "sample_passed", "escalation",
)


def _order_data(order: WorkOrder) -> dict:
    data = order.to_dict()
    data["timestamp"] = order.timestamp
    return data


def _apply_fields(model, data, fields):
    for field in fields:
        if field in data:
            setattr(model, field, data[field])


async def ensure_master_data(db: AsyncSession):
    spare_count = await db.scalar(select(func.count()).select_from(SparePart))
    if not spare_count:
        for row in SPARE_SEEDS:
            db.add(SparePart(**row))
    meter_count = await db.scalar(select(func.count()).select_from(DeviceMeter))
    if not meter_count:
        for row in METER_SEEDS:
            db.add(DeviceMeter(**row))
    batch_count = await db.scalar(select(func.count()).select_from(ProductionBatch))
    if not batch_count:
        for row in PRODUCTION_ORDERS:
            db.add(ProductionBatch(
                order_no=row["order_no"],
                line_id=row["line_id"],
                product=row["product"],
                quantity=row["quantity"],
                remaining=row["quantity"],
                unit_price=row["unit_price"],
                inspection=row.get("inspection", ""),
            ))
    calibration_count = await db.scalar(select(func.count()).select_from(SensorCalibration))
    if not calibration_count:
        for item in calibration_schedule():
            db.add(SensorCalibration(
                device_id=item["device_id"],
                channel=item["channel"],
                due_date=date.fromisoformat(item["due_date"]),
            ))
    await db.flush()


async def _load_stocks(db: AsyncSession):
    result = await db.execute(select(SparePart))
    rows = result.scalars().all()
    return rows, [row.to_dict() for row in rows]


def _write_stocks(rows, stocks):
    by_id = {row.id: row for row in rows}
    for item in stocks:
        by_id[item["id"]].stock = item["stock"]


def _quality_data(alert: QualityAlert) -> dict:
    data = alert.to_dict()
    data["timestamp"] = alert.timestamp
    return data


async def _mark_tool_defect(db: AsyncSession):
    order = next(item for item in PRODUCTION_ORDERS if item["order_no"] == "MO-20261130-01")
    rows = (
        await db.execute(
            select(QualityAlert)
            .where(QualityAlert.production_order == order["order_no"])
            .order_by(desc(QualityAlert.timestamp))
        )
    ).scalars().all()
    target = next((row for row in rows if row.status in OPEN_QUALITY), None)
    if target is None:
        target = QualityAlert(
            production_order=order["order_no"],
            product=order["product"],
            quantity=order["quantity"],
            line_id=order["line_id"],
            line_name="机加一线",
            alert_level="警告",
            action="主轴核查发现刀具或锥孔异常，改为加严抽检",
            detail="刀具或锥孔异常",
            status="加严抽检",
            cause_devices="CNC-001",
            inspection_items=order["inspection"],
            sample_passed=0,
        )
        db.add(target)
        return
    target.status = "加严抽检"
    target.alert_level = "警告"
    target.action = "主轴核查发现刀具或锥孔异常，改为加严抽检"
    target.cause_devices = "CNC-001"
    target.inspection_items = order["inspection"]
    target.sample_passed = 0
    target.detail = "刀具或锥孔异常"
    target.escalation = None


async def _calibration_rows(db: AsyncSession):
    rows = (await db.execute(select(SensorCalibration))).scalars().all()
    return [row.to_dict() for row in rows]


async def _open_quality(db: AsyncSession):
    rows = (
        await db.execute(select(QualityAlert).order_by(desc(QualityAlert.timestamp)))
    ).scalars().all()
    grouped = {}
    for row in rows:
        if row.status not in OPEN_QUALITY:
            continue
        grouped.setdefault(row.production_order, []).append(row)
    open_by_order = {}
    models = {}
    for order_no, items in grouped.items():
        primary = items[0]
        models[primary.id] = primary
        open_by_order[order_no] = _quality_data(primary)
        for extra in items[1:]:
            extra.status = "已关闭"
            extra.detail = ((extra.detail or "") + "；由更新的放行记录接管").strip("；")
    return open_by_order, models


def _apply_quality(db: AsyncSession, saved, models):
    for item in saved:
        if item.get("id") in models:
            _apply_fields(models[item["id"]], item, QUALITY_FIELDS)
        else:
            db.add(QualityAlert(**{field: item.get(field) for field in QUALITY_FIELDS}))


async def _load_plant(db: AsyncSession):
    stock_rows, stocks = await _load_stocks(db)
    meter_rows = (await db.execute(select(DeviceMeter))).scalars().all()
    meters = [
        {
            "device_id": row.device_id,
            "task": row.task,
            "interval_hours": row.interval_hours,
            "hours": row.hours,
            "assigned_to": row.assigned_to,
            "updated_at": row.updated_at,
        }
        for row in meter_rows
    ]
    open_orders = (
        await db.execute(select(WorkOrder).where(WorkOrder.status.in_(["待处理", "进行中"])))
    ).scalars().all()
    history_rows = (await db.execute(select(FaultLog))).scalars().all()
    open_quality, quality_models = await _open_quality(db)
    loss_rows = (
        await db.execute(select(LineLoss).where(LineLoss.status == "未结"))
    ).scalars().all()
    stored = await _calibration_rows(db)
    notes = {}
    for device in simulator.get_device_list():
        note = device_calibration(device["device_id"], stored=stored)["note"]
        if note:
            notes[device["device_id"]] = note
    open_fault_orders = {}
    for order in open_orders:
        if (order.order_kind or "故障") == "故障":
            open_fault_orders.setdefault(order.device_id, order.order_number)
    plant = {
        "stocks": stocks,
        "meters": meters,
        "open_pm_devices": [order.device_id for order in open_orders if order.order_kind == "保养"],
        "open_energy_devices": [order.device_id for order in open_orders if order.order_kind == "能耗"],
        "fault_history": [
            {"device_id": row.device_id, "fault_type": row.fault_type, "timestamp": row.timestamp}
            for row in history_rows
        ],
        "open_quality": open_quality,
        "open_losses": [row.to_dict() | {"opened_at": row.opened_at, "closed_at": row.closed_at} for row in loss_rows],
        "calibration_notes": notes,
        "calibrations": calibration_schedule(stored=stored),
        "open_fault_orders": open_fault_orders,
        "batches": [row.to_dict() for row in (await db.execute(select(ProductionBatch))).scalars().all()],
    }
    return plant, stock_rows, meter_rows, quality_models


async def _apply_loss_changes(db: AsyncSession, changes):
    for change in changes:
        if change.get("id"):
            row = await db.get(LineLoss, change["id"])
            if row is None:
                continue
            row.pieces = change["pieces"]
            row.amount = change["amount"]
            row.status = change["status"]
            row.closed_at = change.get("closed_at")
            row.production_order = change.get("production_order") or row.production_order
        elif change.get("status") == "未结":
            db.add(LineLoss(
                line_id=change["line_id"],
                production_order=change.get("production_order") or "",
                pieces=change["pieces"],
                amount=change["amount"],
                status="未结",
                opened_at=change.get("opened_at") or datetime.utcnow(),
            ))


def _mark_booked(lines, changes):
    booked = {item["line_id"] for item in changes if item.get("status") == "未结"}
    for line in lines:
        if line.get("loss_amount") and line["line_id"] in booked:
            line["loss_status"] = "未结"
        else:
            line["loss_status"] = None
    return lines


async def _book_current_lines(db: AsyncSession):
    latest = await load_latest_sensor_logs(db)
    monitor_results = [
        {"device_id": row.device_id, "alert_level": row.alert_level}
        for row in latest
    ]
    alerts = (await db.execute(select(QualityAlert))).scalars().all()
    batches = [row.to_dict() for row in (await db.execute(select(ProductionBatch))).scalars().all()]
    lines = attach_line_loss(
        overlay_release(build_line_status(monitor_results), [row.to_dict() for row in alerts]),
        batches,
    )
    loss_rows = (
        await db.execute(select(LineLoss).where(LineLoss.status == "未结"))
    ).scalars().all()
    open_rows = [
        row.to_dict() | {"opened_at": row.opened_at, "closed_at": row.closed_at}
        for row in loss_rows
    ]
    changes = sync_line_losses(open_rows, lines)
    await _apply_loss_changes(db, changes)
    return _mark_booked(lines, changes)


async def _save_recovery(db: AsyncSession, device_id: str, kind: str, order_number: str):
    if kind not in ("故障", "能耗"):
        return
    existing = (
        await db.execute(
            select(DeviceRecovery).where(
                DeviceRecovery.device_id == device_id,
                DeviceRecovery.kind == kind,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(DeviceRecovery(device_id=device_id, kind=kind, pending=True, source_order=order_number))
    else:
        existing.pending = True
        existing.source_order = order_number


async def load_latest_sensor_logs(db: AsyncSession) -> List[SensorLog]:
    latest = (
        select(
            SensorLog.device_id,
            func.max(SensorLog.timestamp).label("latest_ts"),
        )
        .group_by(SensorLog.device_id)
        .subquery()
    )
    query = select(SensorLog).join(
        latest,
        (SensorLog.device_id == latest.c.device_id)
        & (SensorLog.timestamp == latest.c.latest_ts),
    )
    result = await db.execute(query)
    return result.scalars().all()


@app.on_event("startup")
async def startup_event():
    await init_db()
    async with async_session_maker() as db:
        await ensure_master_data(db)
        await db.commit()
    logger.info("Application started successfully")


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": utc_iso(datetime.utcnow()),
        "version": "1.0.0",
    }


@app.get("/devices")
async def get_devices(db: AsyncSession = Depends(get_db)):
    try:
        devices = simulator.get_device_list()
        latest_logs = await load_latest_sensor_logs(db)
        stored = await _calibration_rows(db)
        status_by_device = {log.device_id: log.alert_level for log in latest_logs}
        for device in devices:
            device["status"] = status_by_device.get(device["device_id"], "无数据")
            calibration = device_calibration(device["device_id"], stored=stored)
            device["calibration"] = calibration["state"]
            device["calibration_note"] = calibration["note"]
        return {
            "success": True,
            "data": devices,
            "count": len(devices),
        }
    except Exception as e:
        logger.error(f"Error getting devices: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/status")
async def get_status(db: AsyncSession = Depends(get_db)):
    try:
        latest_logs = await load_latest_sensor_logs(db)
        known_ids = {device["id"] for device in simulator.devices}
        relevant_logs = [log for log in latest_logs if log.device_id in known_ids] or latest_logs

        critical_count = sum(1 for log in relevant_logs if log.alert_level == "严重")
        warning_count = sum(1 for log in relevant_logs if log.alert_level == "警告")
        normal_count = sum(1 for log in relevant_logs if log.alert_level == "正常")
        total_devices = len(simulator.devices) or len(relevant_logs)
        logged_ids = {log.device_id for log in relevant_logs}
        no_data_count = len(known_ids - logged_ids)
        newest = max((log.timestamp for log in relevant_logs), default=None)

        return {
            "success": True,
            "data": {
                "total_devices": total_devices,
                "critical_alerts": critical_count,
                "warning_alerts": warning_count,
                "normal_devices": normal_count,
                "no_data_devices": no_data_count,
                "last_update": utc_iso(newest) if newest else utc_iso(datetime.utcnow()),
            }
        }
    except Exception as e:
        logger.error(f"Error getting status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/run_diagnosis")
async def run_diagnosis(db: AsyncSession = Depends(get_db)):
    try:
        logger.info("Starting diagnosis workflow via API")
        await ensure_master_data(db)
        recoveries = (
            await db.execute(select(DeviceRecovery).where(DeviceRecovery.pending.is_(True)))
        ).scalars().all()
        recovered = [row.device_id for row in recoveries if row.kind == "故障"]
        energy_recovered = [row.device_id for row in recoveries if row.kind == "能耗"]
        sensor_data_list = simulator.generate_sensor_data(recovered, energy_recovered)
        plant, stock_rows, meter_rows, quality_models = await _load_plant(db)
        plant["recovered_devices"] = recovered
        plant["energy_recovered_devices"] = energy_recovered

        result = await workflow.run(sensor_data_list, plant)
        if result.get("error"):
            raise HTTPException(status_code=500, detail=result["error"])

        levels = {
            item["device_id"]: item.get("alert_level", "正常")
            for item in result.get("monitor_results", [])
        }
        sensor_fields = ("device_id", "device_type", "timestamp", "temperature", "vibration", "current", "pressure")
        for sensor_data in sensor_data_list:
            payload = {field: sensor_data[field] for field in sensor_fields}
            payload["alert_level"] = levels.get(sensor_data["device_id"], "正常")
            db.add(SensorLog(**payload))

        for diagnosis in result.get("diagnosis_results", []):
            db.add(FaultLog(
                device_id=diagnosis["device_id"],
                alert_level=diagnosis["alert_level"],
                fault_type=diagnosis["primary_fault"],
                probability=diagnosis["primary_probability"],
                diagnosis_detail=diagnosis.get("diagnosis_detail"),
            ))

        for report in result.get("reports", []):
            db.add(Report(**report))

        fault_orders = result.get("fault_orders") or []
        pm_orders = result.get("pm_orders") or []
        energy_orders = result.get("energy_orders") or []
        for row, meter in zip(meter_rows, result.get("meters") or []):
            row.hours = meter["hours"]
            if meter.get("updated_at") is not None:
                row.updated_at = meter["updated_at"]
        _write_stocks(stock_rows, result.get("stocks") or [])
        for order in fault_orders + pm_orders + energy_orders:
            db.add(WorkOrder(**{field: order.get(field) for field in ORDER_FIELDS}))
        _apply_quality(db, result.get("quality_saved") or [], quality_models)
        for row in result.get("energy_records") or []:
            db.add(EnergyRecord(**row))
        await _apply_loss_changes(db, result.get("loss_changes") or [])
        for recovery in recoveries:
            recovery.pending = False
        await db.flush()

        open_orders = (
            await db.execute(
                select(WorkOrder).where(WorkOrder.status.in_(["待处理", "进行中"]))
            )
        ).scalars().all()
        andon_count = 0
        for order in open_orders:
            data = _order_data(order)
            annotate_escalation(data)
            order.escalation = data.get("escalation")
            if order.escalation and "超时" in (order.escalation or "") and not order.acknowledged:
                andon_count += 1

        lines = _mark_booked(result.get("lines") or [], result.get("loss_changes") or [])
        trace = build_workflow_trace(
            result.get("monitor_results") or [],
            result.get("diagnosis_results") or [],
            result.get("maintenance_plans") or [],
            fault_orders + pm_orders + energy_orders,
            result.get("reports") or [],
            result.get("quality_saved") or [],
            lines,
            result.get("energy_records") or [],
            recovered,
            result.get("fault_follow_ups") or [],
        )
        follow_ups = {item["order_number"]: item for item in result.get("fault_follow_ups") or []}
        if follow_ups:
            existing_orders = (
                await db.execute(select(WorkOrder).where(WorkOrder.order_number.in_(list(follow_ups))))
            ).scalars().all()
            for existing in existing_orders:
                note = follow_ups[existing.order_number]["note"]
                kept = [
                    part for part in (existing.repeat_note or "").split("；")
                    if part and not part.startswith("本轮仍诊断为")
                ]
                kept.append(note)
                existing.repeat_note = "；".join(kept)
        db.add(WorkflowRun(summary=trace["summary"], trace=json.dumps(trace, ensure_ascii=False)))
        await db.commit()
        logger.info("Diagnosis workflow completed and saved to database")

        energy_records = result.get("energy_records") or []
        return {
            "success": True,
            "data": {
                "monitor_summary": result.get("monitor_summary"),
                "diagnosis_count": len(result.get("diagnosis_results", [])),
                "work_order_count": len(fault_orders) + len(pm_orders) + len(energy_orders),
                "report_count": len(result.get("reports", [])),
                "quality_alert_count": len(result.get("quality_saved") or []),
                "energy_abnormal_count": sum(1 for row in energy_records if row["status"] == "偏高"),
                "pm_count": len(pm_orders),
                "energy_order_count": len(energy_orders),
                "andon_count": andon_count,
                "recovered_devices": recovered,
                "lines": lines,
            },
            "message": "Diagnosis completed successfully"
        }
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        logger.error(f"Error running diagnosis: {str(e)}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/work_orders")
async def get_work_orders(
    limit: int = 50,
    status: str = None,
    db: AsyncSession = Depends(get_db)
):
    try:
        query = select(WorkOrder).order_by(desc(WorkOrder.timestamp))
        
        if status:
            query = query.where(WorkOrder.status == status)
        
        query = query.limit(limit)
        
        result = await db.execute(query)
        work_orders = result.scalars().all()
        changed = False
        for order in work_orders:
            data = _order_data(order)
            before = order.escalation
            annotate_escalation(data)
            if data.get("escalation") != before:
                order.escalation = data.get("escalation")
                changed = True
        if changed:
            await db.commit()
        
        return {
            "success": True,
            "data": [wo.to_dict() for wo in work_orders],
            "count": len(work_orders),
        }
        
    except Exception as e:
        logger.error(f"Error getting work orders: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.patch("/work_orders/{order_number}")
async def update_work_order_status(
    order_number: str,
    body: WorkOrderStatusBody,
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await db.execute(select(WorkOrder).where(WorkOrder.order_number == order_number))
        order = result.scalar_one_or_none()
        if order is None:
            raise HTTPException(status_code=404, detail="工单不存在")

        data = _order_data(order)
        if body.arrive:
            stock_rows, stocks = await _load_stocks(db)
            try:
                receive_spare(data, stocks)
            except ValueError as error:
                raise HTTPException(status_code=400, detail=str(error))
            _write_stocks(stock_rows, stocks)
            _apply_fields(order, data, ORDER_FIELDS)
        elif body.ack:
            try:
                acknowledge_escalation(data)
            except ValueError as error:
                raise HTTPException(status_code=400, detail=str(error))
            _apply_fields(order, data, ORDER_FIELDS)
        elif body.check:
            try:
                if body.check in ("复测仍异常", "复测正常"):
                    confirm_retest(data, body.check == "复测仍异常")
                else:
                    confirm_spindle_tool(data, body.check == "刀具正常")
            except ValueError as error:
                raise HTTPException(status_code=400, detail=str(error))
            if body.check in ("刀具正常", "复测仍异常"):
                stock_rows, stocks = await _load_stocks(db)
                apply_spares([data], stocks)
                _write_stocks(stock_rows, stocks)
                annotate_escalation(data)
            elif body.check == "刀具异常":
                await _mark_tool_defect(db)
            _apply_fields(order, data, ORDER_FIELDS)
        else:
            if body.status == "已完成" and order.check_stage == "待核查刀具":
                raise HTTPException(status_code=400, detail="请先确认刀具和锥孔")
            if body.status == "已完成" and order.check_stage == "待复测":
                raise HTTPException(status_code=400, detail="请先复测超期传感器")
            allowed = WORK_ORDER_TRANSITIONS.get(order.status, set())
            if body.status not in allowed:
                raise HTTPException(
                    status_code=400,
                    detail=f"工单当前是{order.status}，不能改为{body.status}",
                )
            if body.status == "已完成":
                stock_rows, stocks = await _load_stocks(db)
                meter = (
                    await db.execute(select(DeviceMeter).where(DeviceMeter.device_id == order.device_id))
                ).scalar_one_or_none()
                meter_data = {"hours": meter.hours} if meter is not None else None
                kind = complete_work(data, stocks, meter_data)
                _write_stocks(stock_rows, stocks)
                if meter is not None and meter_data is not None:
                    meter.hours = meter_data["hours"]
                if kind in ("故障", "能耗"):
                    await _save_recovery(db, order.device_id, kind, order.order_number)
                order.spare_note = data.get("spare_note")
            if body.status == "已取消":
                stock_rows, stocks = await _load_stocks(db)
                if return_reservation(data, stocks):
                    _write_stocks(stock_rows, stocks)
                    order.spare_note = data["spare_note"]
            order.status = body.status

        await db.commit()
        await db.refresh(order)
        return {"success": True, "data": order.to_dict()}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating work order: {str(e)}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/production_orders/{order_no}/output")
async def report_production_output(
    order_no: str,
    body: OutputBody,
    db: AsyncSession = Depends(get_db),
):
    row = await db.get(ProductionBatch, order_no)
    if row is None:
        raise HTTPException(status_code=404, detail="没有这张生产订单")
    data = row.to_dict()
    try:
        report_output(data, body.pieces)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    row.remaining = data["remaining"]
    await db.flush()
    await _book_current_lines(db)
    await db.commit()
    await db.refresh(row)
    return {"success": True, "data": row.to_dict()}


@app.get("/lines")
async def get_lines(db: AsyncSession = Depends(get_db)):
    lines = await _book_current_lines(db)
    await db.commit()
    return {"success": True, "data": lines}


@app.get("/quality_alerts")
async def get_quality_alerts(limit: int = 50, db: AsyncSession = Depends(get_db)):
    try:
        query = select(QualityAlert).order_by(desc(QualityAlert.timestamp)).limit(limit)
        result = await db.execute(query)
        alerts = result.scalars().all()
        changed = False
        for alert in alerts:
            data = _quality_data(alert)
            before = alert.escalation
            refresh_first_piece(data)
            if data.get("escalation") != before:
                alert.escalation = data.get("escalation")
                changed = True
        if changed:
            await db.commit()
        return {"success": True, "data": [item.to_dict() for item in alerts], "count": len(alerts)}
    except Exception as e:
        logger.error(f"Error getting quality alerts: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.patch("/quality_alerts/{alert_id}")
async def update_quality_alert(
    alert_id: int,
    body: QualityResultBody,
    db: AsyncSession = Depends(get_db),
):
    try:
        alert = await db.get(QualityAlert, alert_id)
        if alert is None:
            raise HTTPException(status_code=404, detail="质量风险不存在")
        data = _quality_data(alert)
        try:
            record_quality_result(data, body.result)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error))
        _apply_fields(alert, data, QUALITY_FIELDS)
        await db.flush()
        await _book_current_lines(db)
        await db.commit()
        await db.refresh(alert)
        return {"success": True, "data": alert.to_dict()}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating quality alert: {str(e)}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/calibrations")
async def get_calibrations(db: AsyncSession = Depends(get_db)):
    stored = await _calibration_rows(db)
    return {"success": True, "data": calibration_schedule(stored=stored)}


@app.post("/calibrations/{device_id}/{channel}")
async def complete_calibration(device_id: str, channel: str, db: AsyncSession = Depends(get_db)):
    row = (
        await db.execute(
            select(SensorCalibration).where(
                SensorCalibration.device_id == device_id,
                SensorCalibration.channel == channel,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="没有这条校准计划")
    row.due_date = renew_calibration()
    await db.commit()
    await db.refresh(row)
    stored = await _calibration_rows(db)
    return {"success": True, "data": device_calibration(device_id, stored=stored)}


@app.get("/handover")
async def get_handover(db: AsyncSession = Depends(get_db)):
    devices = simulator.get_device_list()
    latest = await load_latest_sensor_logs(db)
    status_by_device = {log.device_id: log.alert_level for log in latest}
    for device in devices:
        device["status"] = status_by_device.get(device["device_id"], "无数据")
    orders = (
        await db.execute(select(WorkOrder).order_by(desc(WorkOrder.timestamp)))
    ).scalars().all()
    alerts = (
        await db.execute(select(QualityAlert).order_by(desc(QualityAlert.timestamp)))
    ).scalars().all()
    sheet = build_handover(
        devices,
        [row.to_dict() for row in orders],
        [row.to_dict() for row in alerts],
    )
    stored = await _calibration_rows(db)
    schedule = calibration_schedule(stored=stored)
    sheet["overdue_calibrations"] = [row for row in schedule if row["state"] == "超期"]
    sheet["due_calibrations"] = [row for row in schedule if row["state"] != "有效"]
    last = (
        await db.execute(select(ShiftHandover).order_by(desc(ShiftHandover.timestamp)).limit(1))
    ).scalar_one_or_none()
    sheet["last_confirmation"] = last.to_dict() if last else None
    return {"success": True, "data": sheet}


@app.post("/handover/confirm")
async def confirm_handover(
    body: HandoverConfirmBody = None,
    db: AsyncSession = Depends(get_db),
):
    current = await get_handover(db)
    sheet = current["data"]
    confirmer = (body.confirmer if body and body.confirmer else "当班班长")
    handed = handover_record(sheet)
    record = ShiftHandover(
        confirmer=confirmer,
        critical_count=len(sheet["critical_devices"]),
        urgent_count=len(sheet["urgent_orders"]),
        quality_count=len(sheet["quality_holds"]),
        calibration_count=len(sheet["due_calibrations"]),
        note="已确认本班未关闭事项",
        payload=json.dumps(handed, ensure_ascii=False),
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return {"success": True, "data": record.to_dict()}


OPEN_ORDER_STATUS = ("待处理", "进行中")


def _spare_matches(part: SparePart, order: WorkOrder, devices: dict) -> bool:
    if order.fault_type != part.fault_type:
        return False
    if part.device_id:
        return order.device_id == part.device_id
    return (devices.get(order.device_id) or {}).get("type") == part.device_type


def _holder(order: WorkOrder) -> dict:
    return {
        "order_number": order.order_number,
        "device_id": order.device_id,
        "status": order.status,
        "maintenance_action": order.maintenance_action,
        "spare_note": order.spare_note or "",
        "timestamp": utc_iso(order.timestamp),
    }


@app.get("/spares")
async def get_spares(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(SparePart).order_by(SparePart.id))).scalars().all()
    linked = (
        await db.execute(
            select(WorkOrder)
            .where(WorkOrder.part_name.isnot(None), WorkOrder.part_name != "")
            .order_by(desc(WorkOrder.timestamp))
            .limit(200)
        )
    ).scalars().all()
    open_faults = (
        await db.execute(
            select(WorkOrder)
            .where(WorkOrder.status.in_(OPEN_ORDER_STATUS), WorkOrder.order_kind == "故障")
            .order_by(desc(WorkOrder.timestamp))
        )
    ).scalars().all()
    devices = device_by_id()
    data = []
    for row in rows:
        item = row.to_dict()
        matched = [order for order in linked if order.part_name == row.part_name]
        item["holders"] = [
            _holder(order) for order in matched if order.status in OPEN_ORDER_STATUS
        ]
        held = {order["order_number"] for order in item["holders"]}
        item["recent_order"] = _holder(matched[0]) if matched else None
        item["related"] = [
            _holder(order)
            for order in open_faults
            if order.order_number not in held and _spare_matches(row, order, devices)
        ]
        data.append(item)
    return {"success": True, "data": data}


@app.get("/maintenance")
async def get_maintenance(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(DeviceMeter).order_by(DeviceMeter.device_id))).scalars().all()
    orders = (
        await db.execute(
            select(WorkOrder)
            .where(WorkOrder.order_kind == "保养")
            .order_by(desc(WorkOrder.timestamp))
            .limit(40)
        )
    ).scalars().all()
    open_by_device = {}
    for order in orders:
        if order.status in OPEN_ORDER_STATUS and order.device_id not in open_by_device:
            open_by_device[order.device_id] = order
    data = []
    for row in rows:
        item = row.to_dict()
        order = open_by_device.get(row.device_id)
        item["open_order"] = order.order_number if order else None
        item["open_status"] = order.status if order else None
        item["open_action"] = order.maintenance_action if order else None
        data.append(item)
    return {
        "success": True,
        "data": data,
        "orders": [order.to_dict() for order in orders],
    }


async def _ensure_workflow_trace(db: AsyncSession):
    existing = await db.scalar(select(func.count()).select_from(WorkflowRun))
    if existing:
        return
    latest = await load_latest_sensor_logs(db)
    if not latest:
        return
    start = min(row.timestamp for row in latest) - timedelta(seconds=1)
    end = max(row.timestamp for row in latest) + timedelta(seconds=30)
    faults = (
        await db.execute(
            select(FaultLog).where(FaultLog.timestamp >= start, FaultLog.timestamp <= end)
        )
    ).scalars().all()
    orders = (
        await db.execute(
            select(WorkOrder).where(WorkOrder.timestamp >= start, WorkOrder.timestamp <= end)
        )
    ).scalars().all()
    reports = (
        await db.execute(
            select(Report).where(Report.timestamp >= start, Report.timestamp <= end)
        )
    ).scalars().all()
    alerts = (await db.execute(select(QualityAlert))).scalars().all()
    open_alerts = [row.to_dict() for row in alerts if row.status in OPEN_QUALITY]
    monitor = []
    for row in latest:
        anomalies = describe_sensor_anomalies(row.temperature, row.vibration, row.current, row.pressure)
        if row.alert_level != "正常" and not anomalies:
            anomalies = [
                f"温度 {row.temperature:.1f}，振动 {row.vibration:.2f}，"
                f"电流 {row.current:.1f}，压力 {row.pressure:.2f}"
            ]
        monitor.append({
            "device_id": row.device_id,
            "alert_level": row.alert_level,
            "anomalies": anomalies,
        })
    monitor_levels = [{"device_id": row.device_id, "alert_level": row.alert_level} for row in latest]
    lines = attach_line_loss(overlay_release(build_line_status(monitor_levels), open_alerts))
    open_losses = (
        await db.execute(select(LineLoss).where(LineLoss.status == "未结"))
    ).scalars().all()
    booked = {row.line_id for row in open_losses}
    for line in lines:
        if line.get("loss_amount") and line["line_id"] in booked:
            line["loss_status"] = "未结"
    fault_orders = [order.to_dict() for order in orders if (order.order_kind or "故障") == "故障"]
    plans = [
        {
            "device_id": order["device_id"],
            "primary_fault": order["fault_type"],
            "maintenance_action": order["maintenance_action"],
            "priority": order["priority"],
            "strategy": order.get("description") or "",
        }
        for order in fault_orders
    ]
    trace = build_workflow_trace(
        monitor,
        [
            {
                "device_id": row.device_id,
                "alert_level": row.alert_level,
                "primary_fault": row.fault_type,
                "primary_probability": row.probability,
                "diagnosis_detail": row.diagnosis_detail,
            }
            for row in faults
        ],
        plans,
        [order.to_dict() for order in orders],
        [row.to_dict() for row in reports],
        open_alerts,
        lines,
        [],
    )
    db.add(WorkflowRun(
        timestamp=max(row.timestamp for row in latest),
        summary=trace["summary"],
        trace=json.dumps(trace, ensure_ascii=False),
    ))
    await db.commit()


@app.get("/workflow/runs")
async def list_workflow_runs(limit: int = 8, db: AsyncSession = Depends(get_db)):
    await _ensure_workflow_trace(db)
    rows = (
        await db.execute(select(WorkflowRun).order_by(desc(WorkflowRun.timestamp)).limit(limit))
    ).scalars().all()
    return {
        "success": True,
        "data": [
            {"id": row.id, "timestamp": utc_iso(row.timestamp), "summary": row.summary}
            for row in rows
        ],
    }


@app.get("/workflow/runs/{run_id}")
async def get_workflow_run(run_id: int, db: AsyncSession = Depends(get_db)):
    row = await db.get(WorkflowRun, run_id)
    if row is None:
        raise HTTPException(status_code=404, detail="没有这条诊断记录")
    return {"success": True, "data": row.to_dict()}


@app.get("/energy")
async def get_energy(limit: int = 100, db: AsyncSession = Depends(get_db)):
    try:
        query = select(EnergyRecord).order_by(desc(EnergyRecord.timestamp)).limit(limit)
        result = await db.execute(query)
        records = result.scalars().all()
        return {"success": True, "data": [item.to_dict() for item in records], "count": len(records)}
    except Exception as e:
        logger.error(f"Error getting energy records: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/reports")
async def get_reports(
    limit: int = 20,
    report_type: str = None,
    db: AsyncSession = Depends(get_db)
):
    try:
        query = select(Report).order_by(desc(Report.timestamp))
        
        if report_type:
            query = query.where(Report.report_type == report_type)
        
        query = query.limit(limit)
        
        result = await db.execute(query)
        reports = result.scalars().all()
        
        return {
            "success": True,
            "data": [rpt.to_dict() for rpt in reports],
            "count": len(reports),
        }
        
    except Exception as e:
        logger.error(f"Error getting reports: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/sensor_logs")
async def get_sensor_logs(
    device_id: str = None,
    hours: int = 24,
    limit: int = 1000,
    db: AsyncSession = Depends(get_db)
):
    try:
        time_threshold = datetime.utcnow() - timedelta(hours=hours)
        
        query = select(SensorLog).where(
            SensorLog.timestamp >= time_threshold
        )
        
        if device_id:
            query = query.where(SensorLog.device_id == device_id)
        
        query = query.order_by(desc(SensorLog.timestamp)).limit(limit)
        
        result = await db.execute(query)
        sensor_logs = result.scalars().all()
        
        return {
            "success": True,
            "data": [log.to_dict() for log in sensor_logs],
            "count": len(sensor_logs),
        }
        
    except Exception as e:
        logger.error(f"Error getting sensor logs: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/fault_logs")
async def get_fault_logs(
    device_id: str = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    try:
        query = select(FaultLog).order_by(desc(FaultLog.timestamp))
        
        if device_id:
            query = query.where(FaultLog.device_id == device_id)
        
        query = query.limit(limit)
        
        result = await db.execute(query)
        fault_logs = result.scalars().all()
        
        return {
            "success": True,
            "data": [log.to_dict() for log in fault_logs],
            "count": len(fault_logs),
        }
        
    except Exception as e:
        logger.error(f"Error getting fault logs: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
    )
