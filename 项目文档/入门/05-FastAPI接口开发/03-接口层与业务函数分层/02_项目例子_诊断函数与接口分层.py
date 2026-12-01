"""05-03 接口层与业务函数分层｜项目例子。
输入：脚本和HTTP调用同一诊断服务，再注入服务失败
预期：正式结论都为润滑不足、24小时内检修；失败不返回成功
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from teaching_core.samples import sample
from teaching_core.rules import rule_chain

def diagnosis_service(reading, fail=False):
    if fail:
        raise RuntimeError('教学注入：诊断服务失败')
    result = rule_chain(reading)
    return {'primary_fault': result['diagnosis']['primary_fault'], 'action': result['plan']['maintenance_action']} if result['diagnosis'] else {'primary_fault': '正常', 'action': '不创建故障单'}
app = FastAPI(title='项目例子：诊断分层')
app.state.fail = False

@app.post('/run_diagnosis')
def run_diagnosis():
    try:
        return {'success': True, 'data': diagnosis_service(sample('WARNING'), app.state.fail)}
    except RuntimeError as exc:
        raise HTTPException(500, str(exc)) from exc

def main():
    app.state.fail = False
    direct = diagnosis_service(sample('WARNING'))
    with TestClient(app) as c:
        good = c.post('/run_diagnosis')
        print(good.json())
        assert good.status_code == 200 and good.json()['data'] == direct
        app.state.fail = True
        bad = c.post('/run_diagnosis')
        assert bad.status_code == 500 and 'success' not in bad.json()
    app.state.fail = False
if __name__ == '__main__':
    if '--serve' in sys.argv:
        import uvicorn
        uvicorn.run(app, host='127.0.0.1', port=8002)
    else:
        main()
