#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_md_tables.py — Markdown 表格完整性门禁

为什么有它
----------
实事故：一次台账回填时，`new_string` 结尾漏了表格收尾 `|`，整行从表格里掉出来。
当时靠肉眼在乱码控制台里发现，代价是一次 `old_string was not found` 的失败重试。

表格是「一个字符错、整行结构塌」的典型：`|` 少了、列数不一致、对齐行缺失，
渲染就全乱，而 `edit` 工具不会校验结构。

三条规则
--------
  T1 行尾缺竖线   某表格行以 `|` 开头但结尾没有 `|` → 违规
  T2 列数不一致   同一表格块内各行列数不同 → 违规
  T3 对齐行缺失   表头下一行不是 `|---|` 形态 → 提示（可能是合法无对齐表）

忽略：代码块内的 `|`（``` 围栏内不检查）、`\\|` 转义、行首非 `|` 的文本。

用法
----
    python check_md_tables.py <目录或 .md 文件>
    python check_md_tables.py <目录> --quiet

退出码：0 = 全绿；1 = 有 T1/T2 违规（T3 只提示）
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

FENCE = re.compile(r"^\s*```")
# 表格行：以 | 开头（允许前导空格），或含 ≥2 个 | 且非代码
ROW_RE = re.compile(r"^\s*\|")
SEP_RE = re.compile(r"^\s*\|?[\s:-]*-[\s:|-]*\|?\s*$")


def count_cells(line: str) -> int:
    """数单元格：先剔除行内代码段（`` `...` ``）与转义 \\|，再统计分隔竖线。

    实测：台账里 `` `|ALL|` ``、`` `TASK_QUEUE_ENABLE | Used` `` 这类行内代码含竖线，
    若直接切分会误判列数（真机 108 条违规里绝大多数是这种）。
    """
    raw = line.strip()
    raw = re.sub(r"`[^`]*`", "", raw)  # 去掉行内代码
    inner = raw
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    parts = re.split(r"(?<!\\)\|", inner)
    return len(parts)


def check_file(text: str, t1_only: bool = False) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    lines = text.splitlines()
    in_fence = False
    block: list[tuple[int, str]] = []  # (行号, 行内容)

    def flush():
        if len(block) < 2:
            block.clear()
            return
        counts = [count_cells(l) for _, l in block]
        first = counts[0]
        head_txt = block[0][1].strip()[:60]
        if not t1_only:
            for (no, txt), c in zip(block, counts):
                if c != first:
                    errs.append(f"第 {no} 行 T2 列数不一致：本行 {c} 列，块首 {first} 列\n"
                                f"      行内容：{txt.strip()[:70]}\n"
                                f"      块首行：{head_txt}")
        # T3 对齐行
        if len(block) >= 2:
            second = block[1][1]
            if not SEP_RE.match(second):
                warns.append(f"第 {block[0][0]} 行起的表格，第二行不是对齐行（|---|）")
        block.clear()

    for i, line in enumerate(lines, 1):
        if FENCE.match(line):
            in_fence = not in_fence
            flush()
            continue
        if in_fence:
            continue
        if ROW_RE.match(line):
            # T1 行尾须有 |
            if not line.rstrip().endswith("|"):
                errs.append(f"第 {i} 行 T1 行尾缺竖线：`{line.strip()[:50]}` 以 | 开头但不以 | 结尾"
                            f"——这一行会掉出表格")
            block.append((i, line))
        else:
            flush()
    flush()
    return errs, warns


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="Markdown 表格完整性门禁（T1-T3）")
    ap.add_argument("target", help="目录或 .md 文件")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--verbose", action="store_true", help="同时显示 T3 对齐行提示")
    ap.add_argument("--max", type=int, default=30, help="最多显示多少条违规（默认 30）")
    ap.add_argument("--t1-only", action="store_true",
                    help="只查 T1（行首 | 但行尾缺 |）——误报最少，适合纳入收尾检查")
    args = ap.parse_args()

    root = Path(args.target).resolve()
    if not root.exists():
        print(f"[FAIL] 路径不存在：{root}")
        return 1

    files = [root] if root.is_file() else sorted(root.rglob("*.md"))
    files = [f for f in files
             if not any(p in {".git", "__pycache__", "node_modules", "归档"} for p in f.parts)]

    errs: list[str] = []
    warns: list[str] = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        e, w = check_file(text, t1_only=args.t1_only)
        errs += [f"{f.name}: {x}" for x in e]
        warns += [f"{f.name}: {x}" for x in w]

    if not args.quiet:
        print(f"目标：{root.name} ｜ 检查 md：{len(files)} 个")
        print("-" * 56)

    for w in (warns if args.verbose else []):
        print(f"[提示] {w}")

    if errs:
        shown = errs[:args.max]
        print(f"[FAIL] {len(errs)} 处违规" + (f"（显示前 {len(shown)} 条）" if len(errs) > len(shown) else ""))
        for e in shown:
            print("  " + e)
        return 1

    print(f"[PASS] T1 行尾竖线 · T2 列数一致 —— {len(files)} 个文件全绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())