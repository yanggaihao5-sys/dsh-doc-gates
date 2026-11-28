#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selftest.py — 三个减负工具的自检（工作区内构造，跑完即删）

覆盖：
  N1 next_id 空台账 → C-001
  N2 next_id 有 C-289 → C-290
  N3 next_id --claim 2 → C-290 C-291
  E1 check_edit_target 唯一 → 0
  E2 check_edit_target 重复 6 次 → 1
  E3 check_edit_target 找不到 → 1
  A1 check_anchor 同日 CTRL → 0
  A2 check_anchor 跨日 CTRL → 1
  A3 check_anchor 缺 ctrl → 1
  A4 check_anchor --init 生成模板 → 0
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NEXT_ID = ROOT / "next_id.py"
EDIT_TARGET = ROOT / "check_edit_target.py"
ANCHOR = ROOT / "check_anchor.py"
TMP = ROOT / "_tmp_selftest"


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run([sys.executable] + cmd, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    failures: list[str] = []

    def check(name: str, rc: int, out: str, want_rc: int, want_mark: str) -> None:
        ok = (rc == want_rc) and (want_mark in out)
        print(f"{name:<34}{rc:<6}{want_rc:<6}{'OK' if ok else 'MISMATCH'}")
        if not ok:
            failures.append(name)
            print("  输出：" + out.strip().replace("\n", " / ")[:240])

    print(f"{'用例':<34}{'退出码':<6}{'期望':<6}{'判定'}")
    print("-" * 62)

    try:
        # N1~N3
        ledger = TMP / "ledger.md"
        ledger.write_text("# 台账\n\n", encoding="utf-8")
        rc, out = run([str(NEXT_ID), str(ledger)])
        check("N1 空台账 → C-001", rc, out, 0, "C-001")

        ledger.write_text("# 台账\n\n| C-289 | x |\n| C-285 | y |\n", encoding="utf-8")
        rc, out = run([str(NEXT_ID), str(ledger)])
        check("N2 最大 C-289 → C-290", rc, out, 0, "C-290")

        rc, out = run([str(NEXT_ID), str(ledger), "--claim", "2"])
        check("N3 --claim 2", rc, out, 0, "C-290 C-291")

        # E1~E3
        doc = TMP / "doc.md"
        doc.write_text("| a | b |\n| 1 | 2 |\n", encoding="utf-8")
        rc, out = run([str(EDIT_TARGET), str(doc), "| 1 | 2 |"])
        check("E1 唯一 → PASS", rc, out, 0, "[PASS]")

        doc.write_text("\n".join("| x | y |" for _ in range(6)) + "\n", encoding="utf-8")
        rc, out = run([str(EDIT_TARGET), str(doc), "| x | y |"])
        check("E2 重复 6 次 → FAIL", rc, out, 1, "出现 6 次")

        rc, out = run([str(EDIT_TARGET), str(doc), "| not | there |"])
        check("E3 找不到 → FAIL", rc, out, 1, "出现 0 次")

        # A1~A4
        anchor = TMP / "anchor.json"
        anchor.write_text(json.dumps({
            "A-2": {"axis": "F-TTFT",
                     "ctrl": {"value": 15918.8, "date": "2026-11-27"},
                     "threshold": "-15%", "guards": ["same_day_ctrl_required"]}
        }, ensure_ascii=False), encoding="utf-8")
        rc, out = run([str(ANCHOR), str(anchor), "--today", "2026-11-27"])
        check("A1 同日 CTRL → PASS", rc, out, 0, "[PASS]")

        rc, out = run([str(ANCHOR), str(anchor), "--today", "2026-11-28"])
        check("A2 跨日 CTRL → FAIL", rc, out, 1, "≠ 今日")

        anchor.write_text(json.dumps({
            "A-3": {"axis": "B", "threshold": "-5%"}
        }, ensure_ascii=False), encoding="utf-8")
        rc, out = run([str(ANCHOR), str(anchor), "--today", "2026-11-27"])
        check("A3 缺 ctrl → FAIL", rc, out, 1, "缺 ctrl")

        tmpl = TMP / "tmpl.json"
        rc, out = run([str(ANCHOR), "--init", str(tmpl)])
        check("A4 --init 生成模板", rc, out, 0, "模板已写入")

    finally:
        shutil.rmtree(TMP, ignore_errors=True)

    print("-" * 62)
    if failures:
        print(f"[FAIL] {len(failures)} 例不符合预期：{', '.join(failures)}")
        return 1
    print("[PASS] 10 例全部符合预期 —— 三个减负工具可用")
    return 0


if __name__ == "__main__":
    sys.exit(main())