"""案例04-01 模板只读正式结论。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from copy import deepcopy
from teaching_core.samples import sample
from teaching_core.rules import diagnose
from teaching_core.llm import template_detail

def main():
    conclusion = diagnose(sample("WARNING")); before = deepcopy(conclusion)
    text = template_detail(conclusion)
    print(text)
    assert conclusion == before and "润滑不足" in text
    modified_text = "请当班人员复核：" + text
    assert conclusion == before
    print(modified_text, "正式字段保持不变。")

if __name__ == "__main__": main()
