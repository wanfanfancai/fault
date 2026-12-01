"""05-01 GET路由与JSON响应｜通用例子。
输入：请求/hello与不存在的路径
预期：前者200和JSON，后者404
先看README，预测后运行；main中的断言用于自行检查。
"""
import sys
from fastapi import FastAPI
from fastapi.testclient import TestClient
app = FastAPI(title='通用例子：GET')

@app.get('/hello')
def hello():
    return {'message': '你好', 'lesson': 'GET'}

def main():
    with TestClient(app) as client:
        result = client.get('/hello')
        print(result.status_code, result.json())
        assert result.status_code == 200 and result.json()['message'] == '你好'
        assert client.get('/missing').status_code == 404
if __name__ == '__main__':
    if '--serve' in sys.argv:
        import uvicorn
        uvicorn.run(app, host='127.0.0.1', port=8002)
    else:
        main()
