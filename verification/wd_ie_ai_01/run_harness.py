# -*- coding: utf-8 -*-
"""CLI harness: demand + clean fixture → organize text (reproducible; no DB write).

Usage:
  python verification/wd_ie_ai_01/run_harness.py "依 Model 分組"
  python verification/wd_ie_ai_01/run_harness.py "列出 ART" --json
  python verification/wd_ie_ai_01/run_harness.py "比較 EOLR" --fixture path/to/clean.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from organize import organize_from_fixture  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="WD-IE-AI-01 local organize harness (clean input only)")
    ap.add_argument("demand", help="需求句，例如：依 Model 分組")
    ap.add_argument("--fixture", type=Path, default=None, help="clean fixture JSON path")
    ap.add_argument("--json", action="store_true", help="print full JSON result")
    args = ap.parse_args(argv)

    try:
        result = organize_from_fixture(args.demand, args.fixture)
    except Exception as e:
        print("ERROR:", e, file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["text"], end="" if result["text"].endswith("\n") else "\n")
        print("---")
        print(
            f"mode={result['mode']} rows={result['row_count']} "
            f"write_back={result['write_back']} live_api={result['live_api']} mock={result['mock']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
