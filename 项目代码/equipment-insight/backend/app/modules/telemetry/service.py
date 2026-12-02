from app.core.errors import FeaturePending


class TelemetryService:
    def accept(self, point):
        raise FeaturePending("telemetry.accept")
