"""案例03-05 错误状态与失败中止。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.flow import build_workflow
from teaching_core.samples import sample

def main():
    # 打开公共flow.build_workflow查看guarded：捕获错误，后续节点看到error就不处理。
    for stage in ["monitor", "diagnose"]:
        result = build_workflow(fail_at=stage).invoke({"sensor_data": sample("WARNING"), "trace": []})
        print(stage, "→", result)
        assert result["error"] and not result.get("settled")
        assert "plan_result" not in result and "report_result" not in result
    assert build_workflow().invoke({"sensor_data": sample("WARNING"), "trace": []})["settled"]
    print("invoke返回状态，不代表业务成功；还必须检查error。")

if __name__ == "__main__": main()
