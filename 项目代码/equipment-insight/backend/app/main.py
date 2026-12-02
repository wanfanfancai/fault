from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.errors import DomainError, FeaturePending


def create_app() -> FastAPI:
    application = FastAPI(
        title="设备智察 Equipment Insight",
        description="工业设备实时监测、告警与智能辅助分析。现场订阅、InfluxDB 和外部通知渠道未配置时明确失败。",
        version="0.2.0",
    )

    @application.exception_handler(FeaturePending)
    async def pending_handler(request: Request, error: FeaturePending):
        return JSONResponse(
            status_code=501,
            content={"code": "FEATURE_PENDING", "feature": error.feature, "message": str(error)},
        )

    @application.exception_handler(DomainError)
    async def domain_handler(request: Request, error: DomainError):
        return JSONResponse(status_code=error.status, content={"code": error.code, "message": str(error)})

    application.include_router(router)
    return application


app = create_app()
