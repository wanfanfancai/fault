"""05-02 POST请求与Pydantic校验｜项目例子。
输入：剩余480件，报工15件，再提交缺字段、错误类型、0件和超量
预期：成功剩余465；无效输入被拒绝且不继续扣减
先看README，预测后运行；main中的断言用于自行检查。
"""
import sys
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

class OutputBody(BaseModel):
    pieces: int
app = FastAPI(title='项目例子：报工请求')
app.state.remaining = 480

@app.post('/production_orders/{number}/output')
def output(number: str, body: OutputBody):
    if number != 'MO-001':
        raise HTTPException(404, '没有这张生产订单')
    if body.pieces <= 0 or body.pieces > app.state.remaining:
        raise HTTPException(400, '完工件数不合法')
    app.state.remaining -= body.pieces
    return {'order_no': number, 'remaining': app.state.remaining}

def main():
    app.state.remaining = 480
    with TestClient(app) as c:
        good = c.post('/production_orders/MO-001/output', json={'pieces': 15})
        print(good.json())
        assert good.status_code == 200 and good.json()['remaining'] == 465
        assert c.post('/production_orders/MO-001/output', json={}).status_code == 422
        assert c.post('/production_orders/MO-001/output', json={'pieces': '不是整数'}).status_code == 422
        assert c.post('/production_orders/MO-001/output', json={'pieces': 0}).status_code == 400
        assert c.post('/production_orders/MO-001/output', json={'pieces': 999}).status_code == 400
        assert app.state.remaining == 465
if __name__ == '__main__':
    if '--serve' in sys.argv:
        import uvicorn
        uvicorn.run(app, host='127.0.0.1', port=8002)
    else:
        main()
