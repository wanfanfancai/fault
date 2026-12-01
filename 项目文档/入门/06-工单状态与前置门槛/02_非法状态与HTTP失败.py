"""案例06-02 非法状态与HTTP失败。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel
from teaching_core.orders import transition

class Body(BaseModel): status: str

def create_app():
    app = FastAPI(title="06-02 工单状态")
    app.state.orders = {"WO-001": {"number": "WO-001", "status": "待处理"}}

    @app.get("/work_orders/{number}")
    def get_order(number: str):
        if number not in app.state.orders: raise HTTPException(404, "工单不存在")
        return app.state.orders[number]

    @app.patch("/work_orders/{number}")
    def patch_order(number: str, body: Body):
        order = get_order(number)
        try: return transition(order, body.status)
        except ValueError as exc: raise HTTPException(400, str(exc)) from exc
    return app

app = create_app()

def main():
    with TestClient(create_app()) as client:
        assert client.patch("/work_orders/missing", json={"status": "进行中"}).status_code == 404
        bad = client.patch("/work_orders/WO-001", json={"status": "已完成"})
        assert bad.status_code == 400
        assert client.get("/work_orders/WO-001").json()["status"] == "待处理"
        print("直接完工被拒绝且原状态不变：", bad.json())
        assert client.patch("/work_orders/WO-001", json={"status": "进行中"}).status_code == 200
        assert client.patch("/work_orders/WO-001", json={"status": "已完成"}).status_code == 200

if __name__ == "__main__":
    if "--serve" in sys.argv:
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8002)
    else: main()
