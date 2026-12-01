"""案例05-03 接口触发已有图。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from teaching_core.samples import sample
from teaching_core.flow import build_workflow

app = FastAPI(title="05-03 触发工作流")
app.state.fail_at = None

@app.post("/run_diagnosis")
def run_diagnosis():
    result = build_workflow(fail_at=app.state.fail_at).invoke({"sensor_data": sample("WARNING"), "trace": []})
    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])
    return {"success": True, "data": {"diagnosis_count": 1,
            "primary_fault": result["diagnosis_result"]["primary_fault"],
            "action": result["plan_result"]["maintenance_action"], "trace": result["trace"]}}

def main():
    with TestClient(app) as client:
        good = client.post("/run_diagnosis")
        print(good.status_code, good.json())
        assert good.status_code == 200 and good.json()["data"]["primary_fault"] == "润滑不足"
        app.state.fail_at = "diagnose"
        bad = client.post("/run_diagnosis")
        assert bad.status_code == 500 and "success" not in bad.json()
        print("注入失败→", bad.status_code, bad.json())
    app.state.fail_at = None

if __name__ == "__main__":
    if "--serve" in sys.argv:
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8002)
    else: main()
