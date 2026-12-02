from app.core.errors import ChannelNotConfigured
from app.infrastructure.models import NotificationDeliveryRow


class InboxGateway:
    """站内记录写在通知表自己的回执里，不假装已经发到短信或企业消息。"""

    def send(self, delivery: NotificationDeliveryRow) -> dict:
        return {
            "state": "DELIVERED",
            "channel": "inbox",
            "request_id": delivery.request_id,
            "post": delivery.post,
            "address": delivery.address,
        }

    def query_receipt(self, request_id: str) -> dict:
        return {"found": False, "request_id": request_id}


class UnconfiguredGateway:
    def __init__(self, channel: str):
        self.channel = channel

    def send(self, delivery: NotificationDeliveryRow) -> dict:
        raise ChannelNotConfigured(f"{self.channel} 渠道未配置，不能记成已送达")

    def query_receipt(self, request_id: str) -> dict:
        return {"found": False, "request_id": request_id}


def gateway_for(channel: str):
    if channel == "inbox":
        return InboxGateway()
    return UnconfiguredGateway(channel)
