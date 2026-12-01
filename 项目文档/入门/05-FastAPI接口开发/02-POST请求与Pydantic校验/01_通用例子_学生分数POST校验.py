"""05-02 POST请求与Pydantic校验｜通用例子。
输入：正常成绩、缺字段、错误类型、101分
预期：正常200，结构错误422，业务超范围400
先看README，预测后运行；main中的断言用于自行检查。
"""
import sys
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

class ScoreBody(BaseModel):
    name: str
    score: float
app = FastAPI(title='通用例子：POST')

@app.post('/scores')
def save_score(body: ScoreBody):
    if not 0 <= body.score <= 100:
        raise HTTPException(400, '成绩超出范围')
    return {'name': body.name, 'passed': body.score >= 60}

def main():
    with TestClient(app) as c:
        good = c.post('/scores', json={'name': '小李', 'score': 80})
        print(good.json())
        assert good.status_code == 200 and good.json()['passed']
        assert c.post('/scores', json={'name': '小李'}).status_code == 422
        assert c.post('/scores', json={'name': '小李', 'score': '不是数字'}).status_code == 422
        assert c.post('/scores', json={'name': '小李', 'score': 101}).status_code == 400
if __name__ == '__main__':
    if '--serve' in sys.argv:
        import uvicorn
        uvicorn.run(app, host='127.0.0.1', port=8002)
    else:
        main()
