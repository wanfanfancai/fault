"""05-03 接口层与业务函数分层｜通用例子。
输入：直接调用金额函数，再通过接口提交同一价格和数量
预期：两种入口都得30；业务失败转换为HTTP400
先看README，预测后运行；main中的断言用于自行检查。
"""
import sys
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

def total_price(price, quantity):
    if price < 0 or quantity <= 0:
        raise ValueError('价格数量不合法')
    return price * quantity

class CartBody(BaseModel):
    price: float
    quantity: int
app = FastAPI(title='通用例子：业务分层')

@app.post('/cart/total')
def total(body: CartBody):
    try:
        return {'total': total_price(body.price, body.quantity)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

def main():
    assert total_price(10, 3) == 30
    with TestClient(app) as c:
        good = c.post('/cart/total', json={'price': 10, 'quantity': 3})
        print(good.json())
        assert good.json()['total'] == 30
        assert c.post('/cart/total', json={'price': 10, 'quantity': 0}).status_code == 400
if __name__ == '__main__':
    if '--serve' in sys.argv:
        import uvicorn
        uvicorn.run(app, host='127.0.0.1', port=8002)
    else:
        main()
