"""案例05-01 GET固定JSON。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from fastapi import FastAPI
from fastapi.testclient import TestClient

app = FastAPI(title="05-01 GET入门")

@app.get("/health")
def health(): return {"status": "healthy", "lesson": "05-01"}

def main():
    with TestClient(app) as client:
        r = client.get("/health")
        print(r.status_code, r.json())
        assert r.status_code == 200 and r.json()["status"] == "healthy"
        assert client.get("/missing").status_code == 404

if __name__ == "__main__":
    if "--serve" in sys.argv:
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8002)
    else: main()
