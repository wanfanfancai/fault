"""案例05-02 POST参数校验。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from teaching_core.samples import sample
from teaching_core.rules import monitor

class SensorBody(BaseModel):
    device_id: str
    temperature: float
    vibration: float
    current: float
    pressure: float

app = FastAPI(title="05-02 POST入门")

@app.post("/inspect")
def inspect(body: SensorBody): return monitor(body.model_dump())

def main():
    with TestClient(app) as client:
        r = client.post("/inspect", json=sample("CRITICAL"))
        assert r.status_code == 200 and r.json()["alert_level"] == "严重"
        print("设备严重是有效业务结果：", r.status_code, r.json())
        missing = sample("WARNING"); del missing["pressure"]
        assert client.post("/inspect", json=missing).status_code == 422
        wrong = sample("WARNING"); wrong["temperature"] = "不是数字"
        assert client.post("/inspect", json=wrong).status_code == 422
        print("缺参数/错误类型→422，与设备严重不同。")

if __name__ == "__main__":
    if "--serve" in sys.argv:
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8002)
    else: main()
