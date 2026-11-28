#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_edit_target.py — 编辑前唯一性预检

为什么有它
----------
2026-11-27 实事故：`edit` 报 `old_string matched 6 times`（`▶ 实际：待回填 |`
在台账里出现 6 次），只能重写更长的唯一片段再试；另一次报
`old_string was not found`（回填时丢了表格收尾 `|`）。

这两类失败都能在**编辑前**花 1 秒避免：先数一下目标串出现几次、在哪几行。

用法
----
    python check_edit_target.py <file> "▶ 实际：待回填 |"
    python check_edit_target.py <file> "<old>" --context 60

退出码：0 = 唯一（可安全编辑）；1 = 出现 0 次或多于 1 次
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def find_all(text: str, needle: str) -> list[tuple[int, str]]:
    """返回 [(行号, 该行内容)]，按出现顺序。"""
    hits: list[tuple[int, str]] = []
    start = 0
    while True:
        idx = text.find(needle, start)
        if idx < 0:
            break
        lineno = text.count("\n", 0, idx) + 1
        line_start = text.rfind("\n", 0, idx) + 1
        line_end = text.find("\n", idx)
        if line_end < 0:
            line_end = len(text)
        hits.append((lineno, text[line_start:line_end].strip()))
        start = idx + 1
    return hits


def suggest_unique(text: str, needle: str, hits: list[tuple[int, str]]) -> str:
    """给出建议：把 needle 向两侧扩到唯一（取最长公共可区分前缀/后缀）。"""
    if len(hits) < 2:
        return ""
    # 简单建议：提示用户加上下一行/上一行的独有片段
    lines = text.splitlines()
    out = []
    for no, _ in hits[:5]:
        idx = no - 1
        prev_line = lines[idx - 1].strip()[:40] if idx > 0 else ""
        next_line = lines[idx + 1].strip()[:40] if idx + 1 < len(lines) else ""
        out.append(f"    第 {no} 行：前一行 `{prev_line}` ｜ 后一行 `{next_line}`")
    return "\n".join(out)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="编辑前唯一性预检")
    ap.add_argument("file")
    ap.add_argument("needle", help="要替换的 old_string")
    ap.add_argument("--context", type=int, default=50, help="显示行内容截断长度")
    args = ap.parse_args()

    p = Path(args.file)
    if not p.is_file():
        print(f"[FAIL] 文件不存在：{p}")
        return 1

    text = p.read_text(encoding="utf-8-sig", errors="replace")
    hits = find_all(text, args.needle)

    if not hits:
        print(f"[FAIL] 出现 0 次：`{args.needle[:60]}` 在 {p.name} 里找不到")
        print("  可能原因：上次替换丢字符（如表格收尾 |）、换行符差异、或该段已被改过。")
        print("  建议：先 read 目标区段，逐字复制原文再试。")
        return 1

    if len(hits) == 1:
        no, line = hits[0]
        print(f"[PASS] 唯一匹配：第 {no} 行")
        print(f"  {line[:args.context]}")
        return 0

    print(f"[FAIL] 出现 {len(hits)} 次（edit 会拒绝）：")
    for no, line in hits[:10]:
        print(f"  第 {no} 行：{line[:args.context]}")
    if len(hits) > 10:
        print(f"  …… 其余 {len(hits) - 10} 处省略")
    print("\n可用的区分片段（任选一行，拼成更长的唯一串）：")
    print(suggest_unique(text, args.needle, hits))
    return 1


if __name__ == "__main__":
    sys.exit(main())