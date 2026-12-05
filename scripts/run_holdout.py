"""holdout 盲测执行器：复用 run_acceptance 的全部检查逻辑。"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.run_acceptance as ra  # noqa: E402

HOLDOUT_DIR = ROOT / "tests" / "data" / "holdout"
CASES_PATH = HOLDOUT_DIR / "holdout_cases.jsonl"
MANIFEST_PATH = HOLDOUT_DIR / "holdout_manifest.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="运行 holdout 盲测")
    parser.add_argument("--cases", type=Path, default=CASES_PATH, help="holdout cases jsonl")
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH, help="holdout manifest json")
    parser.add_argument("--prefix", default="holdout", help="报告文件名前缀")
    parser.add_argument(
        "--mode",
        choices=["fake", "real"],
        default=os.getenv("LLM_MODE", "fake"),
        help="LLM 模式；real 会调用真实 API",
    )
    args = parser.parse_args()

    os.environ["LLM_MODE"] = args.mode
    ra.CASES_PATH = args.cases
    ra.MANIFEST_PATH = args.manifest

    manifest, cases = ra.load_cases()

    results: list[dict] = []
    for case in cases:
        result = ra.evaluate_case(case)
        results.append(result)
        print(f"[{result['status']}] {result['id']} {result['dimension']}")

    summary = ra.build_summary(results)

    ra.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = ra.REPORTS_DIR / f"{args.prefix}_{stamp}.json"
    md_path = ra.REPORTS_DIR / f"{args.prefix}_{stamp}.md"

    report = {
        "meta": {
            "suite": manifest.get("suite", "holdout"),
            "seed": manifest.get("seed"),
            "cases_sha256": manifest.get("cases_sha256"),
            "ground_truth_sha256": manifest.get("ground_truth_sha256"),
            "token_measurement": (
                "measured"
                if summary["token_usage"]["measured"]
                else "not_measured_fake_mode"
            ),
            "manual_review_required": True,
        },
        "summary": summary,
        "results": results,
    }

    json_path.write_text(ra.jd(report), encoding="utf-8")
    md_path.write_text(ra.markdown_report(manifest, summary, results), encoding="utf-8")

    print()
    print(f"总计：{summary['total']}")
    print(f"通过：{summary['passed']}")
    print(f"失败：{summary['failed']}")
    print(f"JSON 报告：{json_path}")
    print(f"Markdown 报告：{md_path}")


if __name__ == "__main__":
    main()
