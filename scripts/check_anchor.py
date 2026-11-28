#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_anchor.py — 实验判据锚点检查

为什么有它
----------
2026-11-27 实事故：F 轴 CTRL 若用「昨日 14,357.2 ms」当今日分母，会因跨日漂移
（~20%）把好结果判成坏结果。这类纪律（同日 CTRL、冷启首轮作废、MDE 够不够）
平时靠模型记性，一句「我记得昨天不能当分母」不可靠。

把判据写成结构化锚点，判读前跑一次脚本——纪律就从「记性」变成「检查」。

锚点格式（JSON）
----------------
    {
      "A-2": {
        "axis": "F-TTFT",
        "ctrl": {"value": 15918.8, "unit": "ms", "date": "2026-11-27", "fingerprint": "abc123f"},
        "threshold": "-15%",
        "mde": "6% @3波",
        "guards": ["same_day_ctrl_required", "first_window_cold_void"]
      }
    }

用法
----
    python check_anchor.py 判据锚点.json
    python check_anchor.py 判据锚点.json --today 2026-11-27
    python check_anchor.py --init 判据锚点.json     # 生成模板

退出码：0 = 全部可判；1 = 有不可判（缺 CTRL / 跨日 / 缺阈值）
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

TEMPLATE = {
    "A-2-flashcomm1": {
        "axis": "F-TTFT",
        "ctrl": {"value": 15918.8, "unit": "ms", "date": "2026-11-27", "fingerprint": "abc123f"},
        "threshold": "-15%",
        "mde": "6% @3波",
        "guards": ["same_day_ctrl_required", "first_window_cold_void"],
    }
}


def check_one(name: str, spec: dict, today: date) -> list[str]:
    errs: list[str] = []
    guards = spec.get("guards") or []

    ctrl = spec.get("ctrl")
    if not isinstance(ctrl, dict) or "value" not in ctrl:
        errs.append(f"{name}: 缺 ctrl（判定必须有当日对照值）")
        return errs

    if "same_day_ctrl_required" in guards:
        raw = str(ctrl.get("date", ""))
        try:
            cdate = datetime.strptime(raw[:10], "%Y-%m-%d").date()
        except ValueError:
            errs.append(f"{name}: ctrl.date 非法（{raw!r}），无法验证同日")
            return errs
        if cdate != today:
            errs.append(f"{name}: CTRL 日期 {cdate} ≠ 今日 {today}（跨日漂移会误判，必须重测 CTRL）")

    if not spec.get("threshold"):
        errs.append(f"{name}: 缺 threshold（没有判据阈值无法判）")

    if "first_window_cold_void" in guards:
        # 无法自动验证，明确提示
        errs.append(f"{name}: 提醒——首轮冷启作废，确认结果已剔除 W1 冷启窗")
    return errs


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="实验判据锚点检查")
    ap.add_argument("file", nargs="?", help="锚点 JSON 文件")
    ap.add_argument("--today", help="覆盖今天（YYYY-MM-DD，便于测试）")
    ap.add_argument("--init", metavar="PATH", help="写模板到 PATH 后退出")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if args.init:
        Path(args.init).write_text(
            json.dumps(TEMPLATE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] 模板已写入：{args.init}")
        return 0

    if not args.file:
        print("[FAIL] 缺锚点文件（或用 --init 生成模板）")
        return 1

    p = Path(args.file)
    if not p.is_file():
        print(f"[FAIL] 文件不存在：{p}")
        return 1

    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        print(f"[FAIL] JSON 解析失败：{e}")
        return 1

    today = date.fromisoformat(args.today) if args.today else date.today()
    errs: list[str] = []
    for name, spec in data.items():
        errs += check_one(name, spec, today)

    if not args.quiet:
        print(f"锚点：{p.name} ｜ 实验 {len(data)} 个 ｜ 判定日 {today}")
        print("-" * 56)

    hard = [e for e in errs if "提醒" not in e]
    soft = [e for e in errs if "提醒" in e]

    for e in soft:
        print(f"[提示] {e}")

    if hard:
        print(f"[FAIL] {len(hard)} 个实验不可判：")
        for e in hard:
            print("  " + e)
        return 1

    print(f"[PASS] {len(data)} 个实验判据锚点有效 —— 可放心判读")
    return 0


if __name__ == "__main__":
    sys.exit(main())