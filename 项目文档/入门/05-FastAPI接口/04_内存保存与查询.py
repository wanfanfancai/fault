"""案例05-04 内存保存与查询。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from uuid import uuid4
from fastapi import FastAPI, Query
from fastapi.testclient import TestClient
from teaching_core.samples import sample
from teaching_core.flow import build_workflow

def create_app():
    app = FastAPI(title="05-04 内存记录")
    app.state.orders = []

    @app.post("/run_diagnosis")
    def run_diagnosis():
        result = build_workflow().invoke({"sensor_data": sample("WARNING"), "trace": []})
        assert not result.get("error")
        order = {**result["plan_result"], "order_number": uuid4().hex[:8], "status": "待处理"}
        app.state.orders.append(order)
        return {"success": True, "data": order}

    @app.get("/work_orders")
    def orders(status: str | None = None, limit: int = Query(50, ge=1, le=100)):
        rows = [r for r in app.state.orders if status is None or r["status"] == status]
        return {"success": True, "data": rows[-limit:], "count": len(rows[-limit:])}
    return app

app = create_app()

def main():
    local = create_app()
    with TestClient(local) as client:
        for _ in range(2): assert client.post("/run_diagnosis").status_code == 200
        result = client.get("/work_orders", params={"status": "待处理"}).json()
        print("两次追加→", result)
        assert result["count"] == 2  # 本例尚未实现主题06的旧单复用。
        assert client.get("/work_orders", params={"status": "已完成"}).json()["count"] == 0
        assert client.get("/work_orders", params={"limit": -1}).status_code == 422
    with TestClient(create_app()) as restarted:
        assert restarted.get("/work_orders").json()["count"] == 0
        print("新应用实例模拟重启，内存记录消失。")

if __name__ == "__main__":
    if "--serve" in sys.argv:
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8002)
    else: main()
