"""T3.5：真实 Qwen 手动烟雾测试脚本。

仅在设置 LLM_MODE=real 和 API Key 后手动运行。
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.graph import run


def main():
    question = sys.argv[1] if len(sys.argv) > 1 else "查询各国家销售额前5"

    state = run(question)

    print("问题：", question)
    print("意图：", state.get("intent"))
    print("回答：", state.get("answer"))
    print("节点：", [item["node"] for item in state.get("trace", [])])
    print("数字校验：", state.get("answer_verification"))


if __name__ == "__main__":
    main()
