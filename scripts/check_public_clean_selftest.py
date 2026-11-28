#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_public_clean_selftest.py — 公开仓脱敏门禁的用例（工作区内构造）

用例
----
  P0 干净仓（无戳、相对路径、无备份）        → PASS
  P1 内部戳行                                → P1
  P2 本机绝对路径                            → P2
  P3 备份残留（未进 .gitignore）             → 提示，退出码 0
  P4 备份进 .gitignore 后不提示              → PASS
  P5 --strict 查内部身份                     → P4 违规
  P6 非文本文件（.png）不误报                → PASS
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKER = ROOT / "check_public_clean.py"


def mk(base: Path, rel: str, text: str) -> Path:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    tmp = ROOT / "_tmp_public_case"
    failures: list[str] = []

    def reset() -> None:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)

    def case(name: str, want_rc: int, want_mark: str, extra: list[str] | None = None) -> None:
        p = subprocess.run([sys.executable, str(CHECKER), str(tmp), "--quiet"] + (extra or []),
                           capture_output=True, text=True, encoding="utf-8")
        out = (p.stdout or "") + (p.stderr or "")
        ok = (p.returncode == want_rc) and (want_mark in out)
        print(f"{name:<36}{p.returncode:<6}{want_rc:<6}{'OK' if ok else 'MISMATCH'}")
        if not ok:
            failures.append(name)
            print("  输出：" + out.strip().replace("\n", " / ")[:280])

    print(f"{'用例':<36}{'退出码':<6}{'期望':<6}{'判定'}")
    print("-" * 64)

    try:
        # P0 干净
        reset()
        mk(tmp, "README.md", "# Demo\n\nA public repo.\n")
        mk(tmp, "docs/GUIDE.md", "# Guide\n\nSee README.\n")
        case("P0 干净仓", 0, "[PASS]")

        # P1 内部戳
        reset()
        mk(tmp, "README.md", ">\u0020\U0001F552 v1 · 2026-11-26 11:32 · dsh-agent ｜ 变更：x\n\n# Demo\n")
        case("P1 内部戳行", 1, "P1 内部戳行")

        # P2 本机路径
        reset()
        mk(tmp, "docs/GUIDE.md", "# Guide\n\n数据在 C:\\Users\\alice\\project\\output\n")
        case("P2 本机绝对路径", 1, "P2 本机路径")

        # P3 备份残留（未进 .gitignore）→ 只提示
        reset()
        mk(tmp, "README.md", "# Demo\n")
        mk(tmp, "docs/FINDINGS.md.bak-20261125", "old\n")
        case("P3 备份残留（提示）", 0, "P3 备份残留")

        # P4 备份进 .gitignore 后不提示
        reset()
        mk(tmp, "README.md", "# Demo\n")
        mk(tmp, ".gitignore", "*.bak*\n")
        mk(tmp, "docs/FINDINGS.md.bak-20261125", "old\n")
        p = subprocess.run([sys.executable, str(CHECKER), str(tmp), "--quiet"],
                           capture_output=True, text=True, encoding="utf-8")
        out = (p.stdout or "") + (p.stderr or "")
        ok = p.returncode == 0 and "P3 备份残留" not in out
        print(f"{'P4 gitignore 覆盖后不提示':<36}{p.returncode:<6}{0:<6}{'OK' if ok else 'MISMATCH'}")
        if not ok:
            failures.append("P4 gitignore 覆盖后不提示")
            print("  输出：" + out.strip().replace("\n", " / ")[:280])

        # P5 --strict 查内部身份
        reset()
        mk(tmp, "README.md", "# Demo\n\nmaintained by dsh-agent\n")
        case("P5 --strict 内部身份", 1, "P4 内部身份", ["--strict"])

        # P6 非文本不误报
        reset()
        mk(tmp, "README.md", "# Demo\n")
        (tmp / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"C:\\Users\\alice\\x" * 10)
        case("P6 二进制不误报", 0, "[PASS]")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("-" * 64)
    if failures:
        print(f"[FAIL] {len(failures)} 例不符合预期：{', '.join(failures)}")
        return 1
    print("[PASS] 7 例全部符合预期 —— 公开仓脱敏门禁能抓住真问题")
    return 0


if __name__ == "__main__":
    sys.exit(main())