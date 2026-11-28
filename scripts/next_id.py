#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""next_id.py — 台账编号分配器

为什么有它
----------
实事故：一批手写编号（C-285…C-289）因被占用而整批重编号——本想给某实验条目
用的编号与已有条目冲突。手写编号是纯机械劳动，却最容易出错：占用冲突、跳号、回填时找不到。

用法
----
    python next_id.py "命令台账.md"              → C-290
    python next_id.py <file> --claim 3                 → C-290 C-291 C-292
    python next_id.py <file> --prefix P                → 按 P-xxx 分配
    python next_id.py <file> --digits 4                → C-2900 形态（补零位数）

退出码：0 = 成功；1 = 文件不存在
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ID_RE = re.compile(r"\b([A-Z])-(\d{2,5})\b")


def max_id(text: str, prefix: str) -> int:
    nums = [int(m.group(2)) for m in ID_RE.finditer(text) if m.group(1) == prefix]
    return max(nums) if nums else 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="台账编号分配器")
    ap.add_argument("file", help="台账文件（或目录，扫其中全部 .md）")
    ap.add_argument("--prefix", default="C", help="编号前缀（默认 C）")
    ap.add_argument("--claim", type=int, default=1, help="预占几个编号（默认 1）")
    ap.add_argument("--digits", type=int, default=3, help="补零位数（默认 3）")
    args = ap.parse_args()

    p = Path(args.file)
    if not p.exists():
        print(f"[FAIL] 路径不存在：{p}")
        return 1

    files = [p] if p.is_file() else sorted(p.rglob("*.md"))
    text = ""
    for f in files:
        try:
            text += f.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue

    base = max_id(text, args.prefix)
    ids = [f"{args.prefix}-{i:0{args.digits}d}" for i in range(base + 1, base + 1 + args.claim)]
    print(" ".join(ids) if args.claim > 1 else ids[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())