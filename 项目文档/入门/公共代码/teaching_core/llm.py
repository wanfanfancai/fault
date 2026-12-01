"""不联网的假客户端。available、抛异常和空响应是三个不同分支。"""


def template_detail(conclusion):
    return f"设备{conclusion['device_id']}：规则主故障={conclusion['primary_fault']}，规则分数={conclusion['primary_probability']:.3f}。请按正式维修动作处理。"


class FakeTransport:
    def __init__(self, mode="success", text=None):
        self.mode, self.text, self.calls = mode, text, 0

    def invoke(self, prompt):
        self.calls += 1
        if self.mode == "timeout":
            raise TimeoutError("教学注入：请求已发出但超时")
        if self.mode == "empty":
            return ""
        if self.mode == "none":
            return None
        return self.text if self.text is not None else f"模拟模型说明：{prompt}，建议安排核查。"


class SafeClient:
    def __init__(self, transport, configured=True):
        self.transport, self.configured, self.error = transport, configured, None

    def is_available(self):
        return self.configured

    def invoke(self, prompt):
        try:
            return self.transport.invoke(prompt)
        except Exception as exc:
            self.error = type(exc).__name__
            return None


def generate_detail(conclusion, client):
    if client.is_available():
        text = client.invoke(f"主故障={conclusion['primary_fault']}")
        if text and text.strip():
            return text, "模拟模型"
    return template_detail(conclusion), "模板"
