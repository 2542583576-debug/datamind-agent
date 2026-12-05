"""T4.1：运行 DataMind Agent 离线评测并生成报告。

默认强制 fake 模式，避免误调用真实 API。
"""
from __future__ import annotations

import os
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 默认 fake 模式，保证评测离线、稳定、可重复。
os.environ.setdefault("LLM_MODE", "fake")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.evaluate import (  # noqa: E402
    DEFAULT_CASES_PATH,
    DEFAULT_REPORT_PATH,
    evaluate_all,
    write_markdown_report,
)


def main() -> int:
    summary, results = evaluate_all(DEFAULT_CASES_PATH)
    report_path = write_markdown_report(
        summary,
        results,
        DEFAULT_REPORT_PATH,
    )

    print("DataMind Agent 评测完成")
    print(f"总用例：{summary['total']}")
    print(f"通过：{summary['passed']}")
    print(f"失败：{summary['failed']}")
    print(f"通过率：{summary['pass_rate']:.2%}")
    print(f"报告：{report_path}")

    failed = [result for result in results if not result["passed"]]
    if failed:
        print("\n失败用例：")
        for result in failed:
            print(f"- {result['id']}: {result['question']}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
