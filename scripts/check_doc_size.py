#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_doc_size.py — 文档规模门禁（台账/状态的「尺寸」硬约束）

为什么有它
----------
一次实测：三份 agent 维护的现行台账 / 实验安排 / 实验登记表分别达到 338 KB / 201 KB / 107 KB。

文件到这个体量，助手每次只能读到其中一部分，**没法逐行对照**，于是出现
「台账里明明写对了、它却凭印象重写一遍、把 `--max-tokens` 拼成 `--max_tokens`」。
这跟思考档位关系不大——大文件本身就是失败的结构性原因。

四条规则
--------
  D1 单文件超限   现行文档 > `--max-kb`（默认 64 KB）→ 违规（要求按场景拆分）
  D2 缺索引       有超限文件，但同目录树找不到 索引.md / INDEX.md / README.md → 违规
  D3 状态文件过长 文件名含「工作状态 / 状态 / 进度」且行数 > `--max-lines`（默认 120）
                  → 违规（状态必须「覆盖式更新」而非追加）
  D4 现行混归档   非归档文件里出现「作废 / 已废弃 / Deprecated」标题 → 提示移到归档

不检查（按设计）：
  · `归档/` `archive/` `backup/` `历史/` 等目录 —— 归档本来就该大
  · `.git/` `output/` `.zwork/` `__pycache__/` `node_modules/` `_stamp/` —— 非人读文档

用法
----
    python check_doc_size.py <目录>
    python check_doc_size.py <目录> --max-kb 32 --max-lines 80
    python check_doc_size.py <目录> --quiet

退出码：0 = 全绿；1 = 有违规（逐条给出 文件 · 规则 · 现状 · 该做什么）
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEFAULT_MAX_KB = 64
DEFAULT_MAX_LINES = 120

# 归档类目录：不参与 D1/D2/D4（本来就是大的、旧的）
ARCHIVE_HINTS = ("归档", "archive", "backup", "历史", "old", "deprecated", "deprecated")
# 非人读文档目录：整棵跳过（构建产物 / 原始资料 / 依赖 / 缓存）
SKIP_DIRS = {".git", "output", ".zwork", "__pycache__", "node_modules", "_stamp", ".venv", "venv",
             "build", "dist", "raw", "coverage", ".pytest_cache", "site-packages"}

INDEX_NAMES = ("索引.md", "INDEX.md", "index.md", "README.md", "readme.md", "目录.md")
STATE_HINTS = ("工作状态", "状态", "进度", "status", "STATE")
DEPRECATED_RE = re.compile(r"^#{1,3}\s*.*(作废|已废弃|deprecated|过时)", re.IGNORECASE | re.MULTILINE)


def is_archive(p: Path) -> bool:
    low = str(p).lower()
    return any(h in low for h in ARCHIVE_HINTS)


def is_state_file(p: Path) -> bool:
    return any(h in p.stem for h in STATE_HINTS)


def iter_md(root: Path):
    """遍历 md，跳过 SKIP_DIRS。"""
    for p in root.rglob("*.md"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        yield p


def has_index(root: Path) -> bool:
    for p in root.rglob("*.md"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.name in INDEX_NAMES:
            return True
    return False


def check(root: Path, max_kb: int, max_lines: int) -> tuple[list[str], list[str], list[dict]]:
    """返回 (违规, 提示, 统计)。纯函数式，便于自检。"""
    errs: list[str] = []
    warns: list[str] = []
    stats: list[dict] = []

    files = [p for p in iter_md(root) if not is_archive(p)]
    big: list[dict] = []
    for p in files:
        kb = p.stat().st_size / 1024
        lines = 0
        try:
            lines = len(p.read_text(encoding="utf-8-sig", errors="replace").splitlines())
        except OSError:
            pass
        stats.append({"path": p, "kb": kb, "lines": lines})
        if kb > max_kb:
            big.append({"path": p, "kb": kb, "lines": lines})

    # D1 单文件超限
    for b in sorted(big, key=lambda x: -x["kb"]):
        errs.append(f"D1 文件超限 {b['kb']:.0f} KB（上限 {max_kb}）：{b['path']}\n"
                    f"     → 按场景拆成几个小文件（每类一个），或把作废内容移到 归档/<月份>.md")

    # D2 缺索引
    if big and not has_index(root):
        errs.append(f"D2 缺索引：{root} 下有 {len(big)} 个超限文件，但找不到"
                    f" {' / '.join(INDEX_NAMES[:3])}\n"
                    f"     → 建一份很短的「索引.md」，写明每个文件管什么、什么情况读哪个")

    # D3 状态文件过长（追加式更新的典型症状）
    for s in stats:
        if is_state_file(s["path"]) and s["lines"] > max_lines:
            errs.append(f"D3 状态文件过长 {s['lines']} 行（上限 {max_lines}）：{s['path']}\n"
                        f"     → 改成「覆盖式更新」：只留当前进度 / 下一步 / 未解决问题，"
                        f"历史过程进归档")

    # D4 现行混归档
    for p in files:
        try:
            text = p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        if DEPRECATED_RE.search(text):
            warns.append(f"D4 现行文档含「作废/已废弃」条目：{p}\n"
                         f"     → 把作废命令/小节移到 归档/<年-月>.md，现行文件只留有效的")

    return errs, warns, stats


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="文档规模门禁（D1-D4）")
    ap.add_argument("root", help="要扫描的目录")
    ap.add_argument("--max-kb", type=int, default=DEFAULT_MAX_KB, help=f"单文件上限 KB（默认 {DEFAULT_MAX_KB}）")
    ap.add_argument("--max-lines", type=int, default=DEFAULT_MAX_LINES,
                    help=f"状态文件行数上限（默认 {DEFAULT_MAX_LINES}）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"[FAIL] 目录不存在：{root}")
        return 1

    errs, warns, stats = check(root, args.max_kb, args.max_lines)
    total_kb = sum(s["kb"] for s in stats)

    if not args.quiet:
        print(f"目录：{root} ｜ 现行 md：{len(stats)} 个 ｜ 合计 {total_kb:.0f} KB")
        print(f"阈值：单文件 {args.max_kb} KB · 状态文件 {args.max_lines} 行")
        print("-" * 60)

    for w in warns:
        print(f"[提示] {w}")

    if errs:
        print(f"[FAIL] {len(errs)} 处违规：")
        for e in errs:
            print("  " + e)
        return 1

    print(f"[PASS] D1 单文件≤{args.max_kb}KB · D2 有索引 · D3 状态≤{args.max_lines}行 "
          f"· D4 无混归档 —— {len(stats)} 个文件全绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())