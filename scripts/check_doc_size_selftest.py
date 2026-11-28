#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_doc_size_selftest.py — 文档规模门禁的负向用例（工作区内构造，跑完即删）

用例（每个用例独立构造目录，互不污染）
----
  D0 健康目录（小文件 + 索引）                  → PASS
  D1 单文件超限                                 → D1
  D2 超限但无索引                               → D2
  D3 状态文件行数超限                           → D3
  D4 现行文档含「作废」标题                     → 提示（退出码 0）
  D5 归档目录不报错（归档本来就是大的）         → PASS
  D6 .git / output 等目录跳过                   → PASS
  D7 --max-kb 可调（抬到 1 MB 后 100 KB 文件过） → PASS
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKER = ROOT / "check_doc_size.py"


def mk(base: Path, rel: str, text: str) -> Path:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def big_text(kb: int) -> str:
    """构造约 kb KB 的文本（每行 60 字节）。"""
    line = "| 参数 | 说明 | 示例 | abcdefghijklmnopqrstuvwxyz 0123456789 |\n"
    return line * int(kb * 1024 / len(line.encode("utf-8")))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    tmp = ROOT / "_tmp_docsize_case"
    failures: list[str] = []

    def reset() -> None:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)

    def case(name: str, want_rc: int, want_mark: str,
             extra: list[str] | None = None, forbid: str | None = None) -> None:
        p = subprocess.run([sys.executable, str(CHECKER), str(tmp), "--quiet"] + (extra or []),
                           capture_output=True, text=True, encoding="utf-8")
        out = (p.stdout or "") + (p.stderr or "")
        ok = (p.returncode == want_rc) and (want_mark in out)
        if forbid and forbid in out:
            ok = False
        print(f"{name:<34}{p.returncode:<6}{want_rc:<6}{'OK' if ok else 'MISMATCH'}")
        if not ok:
            failures.append(name)
            print("  输出：" + out.strip().replace("\n", " / ")[:300])

    print(f"{'用例':<34}{'退出码':<6}{'期望':<6}{'判定'}")
    print("-" * 62)

    try:
        # D0 健康：小文件 + 索引
        reset()
        mk(tmp, "索引.md", "# 索引\n\n- 现行命令.md：本机命令\n")
        mk(tmp, "现行命令.md", "# 现行命令\n\n```powershell\nGet-Date\n```\n")
        case("D0 健康目录", 0, "[PASS]")

        # D1 单文件超限
        reset()
        mk(tmp, "命令台账.md", big_text(100))
        case("D1 单文件超限", 1, "D1 文件超限")

        # D2 超限但无索引
        reset()
        mk(tmp, "命令台账.md", big_text(100))
        case("D2 缺索引", 1, "D2 缺索引")

        # D3 状态文件超限
        reset()
        mk(tmp, "工作状态.md", "\n".join(f"- 第 {i} 行" for i in range(200)) + "\n")
        case("D3 状态文件超限", 1, "D3 状态文件过长")

        # D4 作废条目（只提示，退出码 0）
        reset()
        mk(tmp, "实验安排.md", "# 实验安排\n\n## 作废：旧排期\n\n已停用。\n")
        case("D4 现行含作废（仅提示）", 0, "[提示]")

        # D5 归档目录不报错
        reset()
        mk(tmp, "归档/2026-11.md", big_text(120))
        mk(tmp, "索引.md", "# 索引\n")
        case("D5 归档目录不报错", 0, "[PASS]", forbid="D1 文件超限")

        # D6 .git / output / build / raw 跳过
        reset()
        mk(tmp, ".git/notes.md", big_text(200))
        mk(tmp, "output/run.md", big_text(200))
        mk(tmp, "build/_merged.md", big_text(200))
        mk(tmp, "raw/release-notes.md", big_text(200))
        case("D6 .git/output/build/raw 跳过", 0, "[PASS]", forbid="D1 文件超限")

        # D7 --max-kb 可调
        reset()
        mk(tmp, "命令台账.md", big_text(100))
        case("D7 --max-kb 可调", 0, "[PASS]", extra=["--max-kb", "1024"])

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("-" * 62)
    if failures:
        print(f"[FAIL] {len(failures)} 例不符合预期：{', '.join(failures)}")
        return 1
    print("[PASS] 8 例全部符合预期 —— 文档规模门禁能抓住真问题")
    return 0


if __name__ == "__main__":
    sys.exit(main())