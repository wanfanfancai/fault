"""03-02 StateGraph节点与顺序边｜通用例子。
输入：单价100、数量2、九折后加5元运费
预期：节点依次运行，最终185
先看README，预测后运行；main中的断言用于自行检查。
"""
from typing import TypedDict
from langgraph.graph import StateGraph, END

class State(TypedDict, total=False):
    price: float
    quantity: int
    total: float
    payable: float
    trace: list

def calculate(s):
    return {'total': s['price'] * s['quantity'], 'trace': ['计算金额']}

def discount(s):
    return {'payable': s['total'] * 0.9, 'trace': s['trace'] + ['打折']}

def shipping(s):
    return {'payable': s['payable'] + 5, 'trace': s['trace'] + ['加运费']}

def main():
    g = StateGraph(State)
    for name, fn in [('calculate', calculate), ('discount', discount), ('shipping', shipping)]:
        g.add_node(name, fn)
    g.set_entry_point('calculate')
    g.add_edge('calculate', 'discount')
    g.add_edge('discount', 'shipping')
    g.add_edge('shipping', END)
    result = g.compile().invoke({'price': 100, 'quantity': 2})
    print(result)
    assert result['payable'] == 185 and result['trace'] == ['计算金额', '打折', '加运费']
if __name__ == '__main__':
    main()
