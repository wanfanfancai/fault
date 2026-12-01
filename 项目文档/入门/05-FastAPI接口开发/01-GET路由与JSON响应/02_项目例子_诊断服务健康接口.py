"""05-01 GET路由与JSON响应｜项目例子。
输入：请求/health
预期：返回教学健康JSON；不表示数据库和模型已经完成真实探活
先看README，预测后运行；main中的断言用于自行检查。
"""
import sys
from fastapi import FastAPI
from fastapi.testclient import TestClient
app = FastAPI(title='项目例子：健康检查')

@app.get('/health')
def health():
    return {'status': 'healthy', 'service': '设备诊断教学接口'}

def main():
    with TestClient(app) as client:
        result = client.get('/health')
        print(result.status_code, result.json())
        assert result.status_code == 200 and result.json()['status'] == 'healthy'
        assert client.get('/unknown').status_code == 404
if __name__ == '__main__':
    if '--serve' in sys.argv:
        import uvicorn
        uvicorn.run(app, host='127.0.0.1', port=8002)
    else:
        main()
