"""T4.3：生成 DataMind Agent 项目总验收报告。

运行：
    .venv/Scripts/python.exe scripts/build_project_report.py
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent

os.environ.setdefault("LLM_MODE", "fake")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.project_report import (  # noqa: E402
    DEFAULT_EVAL_REPORT_PATH,
    DEFAULT_OUTPUT_PATH,
    DEFAULT_SECURITY_REPORT_PATH,
    build_project_report,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pytest-summary",
        default="168 passed（T4.2 验收记录）",
        help="最近一次 pytest 结果摘要",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT_PATH),
        help="总验收报告输出路径",
    )

    args = parser.parse_args()

    report_path = build_project_report(
        eval_report_path=DEFAULT_EVAL_REPORT_PATH,
        security_report_path=DEFAULT_SECURITY_REPORT_PATH,
        output_path=Path(args.output),
        pytest_summary=args.pytest_summary,
    )

    print("DataMind Agent 项目总验收报告生成完成")
    print(f"报告：{report_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
