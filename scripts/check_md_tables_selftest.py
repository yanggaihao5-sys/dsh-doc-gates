#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_md_tables_selftest.py — 表格完整性门禁用例（工作区内构造）

用例
----
  T0 正常表格                    → PASS
  T1 行尾缺 |（C-272 事故原文）  → T1
  T2 列数不一致                  → T2
  T3 代码块内 | 不误报           → PASS
  T4 转义 \\| 不误判列数         → PASS
  T5 单行表格（不判列数）        → PASS
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKER = ROOT / "check_md_tables.py"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    tmp = ROOT / "_tmp_table_case"
    failures: list[str] = []

    def reset() -> None:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)

    def case(name: str, content: str, want_rc: int, want_mark: str) -> None:
        (tmp / "doc.md").write_text(content, encoding="utf-8")
        p = subprocess.run([sys.executable, str(CHECKER), str(tmp), "--quiet"],
                           capture_output=True, text=True, encoding="utf-8")
        out = (p.stdout or "") + (p.stderr or "")
        ok = (p.returncode == want_rc) and (want_mark in out)
        print(f"{name:<30}{p.returncode:<6}{want_rc:<6}{'OK' if ok else 'MISMATCH'}")
        if not ok:
            failures.append(name)
            print("  输出：" + out.strip().replace("\n", " / ")[:240])

    print(f"{'用例':<30}{'退出码':<6}{'期望':<6}{'判定'}")
    print("-" * 58)

    try:
        reset()
        case("T0 正常表格",
             "| A | B |\n|---|---|\n| 1 | 2 |\n", 0, "[PASS]")

        reset()
        case("T1 行尾缺竖线",
             "| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4\n", 1, "T1 行尾缺竖线")

        reset()
        case("T2 列数不一致",
             "| A | B |\n|---|---|\n| 1 | 2 | 3 |\n", 1, "T2 列数不一致")

        reset()
        case("T3 代码块内不误报",
             "```\n| not | a | table\n```\n", 0, "[PASS]")

        reset()
        case("T4 转义竖线",
             "| A | B |\n|---|---|\n| a\\|b | c |\n", 0, "[PASS]")

        reset()
        case("T5 单行表格",
             "| only | one |\n", 0, "[PASS]")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("-" * 58)
    if failures:
        print(f"[FAIL] {len(failures)} 例不符合预期：{', '.join(failures)}")
        return 1
    print("[PASS] 6 例全部符合预期 —— 表格完整性门禁能抓住真问题")
    return 0


if __name__ == "__main__":
    sys.exit(main())