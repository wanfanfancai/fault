"""03-04 error字段与失败中止｜通用例子。
输入：成功查询和故意查询失败两条路径
预期：失败有error，没有通过结论
先看README，预测后运行；main中的断言用于自行检查。
"""
from typing import TypedDict
from langgraph.graph import StateGraph, END

class State(TypedDict, total=False):
    fail: bool
    score: float
    conclusion: str
    error: str

def lookup(s):
    try:
        if s.get('fail'):
            raise RuntimeError('教学注入：成绩查询失败')
        return {'score': 80}
    except RuntimeError as exc:
        return {'error': str(exc)}

def assess(s):
    if s.get('error'):
        return {}
    return {'conclusion': '通过' if s['score'] >= 60 else '补考'}

def main():
    g = StateGraph(State)
    g.add_node('lookup', lookup)
    g.add_node('assess', assess)
    g.set_entry_point('lookup')
    g.add_edge('lookup', 'assess')
    g.add_edge('assess', END)
    app = g.compile()
    good = app.invoke({'fail': False})
    bad = app.invoke({'fail': True})
    print('成功', good, '失败', bad)
    assert good['conclusion'] == '通过' and bad['error'] and ('conclusion' not in bad)
if __name__ == '__main__':
    main()
