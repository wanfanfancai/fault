class FeaturePending(NotImplementedError):
    """未实现功能不得转换为假成功或设备正常。"""

    def __init__(self, feature: str):
        self.feature = feature
        super().__init__(f"{feature} 尚待实现，参见 CURSOR_HANDOFF.md")


class RetryableDependencyError(RuntimeError):
    """只有确定可重试的外部依赖故障使用此异常。"""


class DomainError(Exception):
    status = 422
    code = "DOMAIN"


class Unauthorized(DomainError):
    status = 401
    code = "UNAUTHORIZED"


class Forbidden(DomainError):
    status = 403
    code = "FORBIDDEN"


class NotFound(DomainError):
    status = 404
    code = "NOT_FOUND"


class Conflict(DomainError):
    status = 409
    code = "CONFLICT"


class NotRecovered(DomainError):
    status = 409
    code = "NOT_RECOVERED"


class StorageUnavailable(DomainError):
    status = 503
    code = "STORAGE_UNAVAILABLE"


class HistoryUnavailable(RuntimeError):
    """历史窗口不可用。告警保持，不把设备改成正常。"""


class ModelNotConfigured(RuntimeError):
    """未配置模型。不得改用虚构报告。"""


class ChannelNotConfigured(RuntimeError):
    """外部通知渠道未配置。不得记成已送达。"""
