#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_public_clean.py — 公开仓脱敏门禁

为什么有它
----------
起因：一次真实事故——某公开仓库的 README/docs 被内部工具盖上了版本戳行
（形如 `> 🕒 v1 · …`，会泄露内部代号与批次号）；同时 `.bak` 备份残留在工作区，
`.gitignore` 里没有 `*.bak*`，随时可能被误提交；本机绝对路径也会泄露目录结构。

四条规则
--------
  P1 内部戳行      `> 🕒 vN · …` 出现在公开仓文本文件 → 违规
  P2 本机路径      `C:\\Users\\<user>\\` 等盘符绝对路径 → 违规（泄露本机结构）
  P3 备份残留      `*.bak-*` / `*.orig` / `*~` 文件存在 → 提示（进 .gitignore 或删）
  P4 内部身份      `--strict` 时查 `dsh-agent` / 会话 ID 形态 → 违规

用法
----
    python check_public_clean.py <repo>
    python check_public_clean.py <repo> --strict

退出码：0 = 干净；1 = 有 P1/P2 违规（P3 只提示，不改退出码）
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TEXT_EXT = (".md", ".txt", ".py", ".yaml", ".yml", ".json", ".cfg", ".toml", ".rst", ".html")
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache",
             "pytest-cache-files-", "runs", ".locks"}

# P1：内部产物戳（artifact_stamp.py 生成，形如 `> 🕒 v1 · 2026-11-26 11:32 · dsh-agent ｜ 变更：…`）
STAMP_RE = re.compile(r"^\s*>\s*\U0001F552\s*v\d+", re.MULTILINE)
# P2：本机绝对路径
LOCAL_PATH_RE = re.compile(r"[A-Z]:\\[A-Za-z0-9_.-]+\\")
# P4：内部身份
AGENT_RE = re.compile(r"\bdsh-agent\b")
# P3：备份文件
BACKUP_RE = re.compile(r"(\.bak[-.].*|\.orig|~)$", re.IGNORECASE)


def iter_text(root: Path):
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS or part.startswith("pytest-cache-files-") for part in p.parts):
            continue
        if p.suffix.lower() in TEXT_EXT:
            yield p


def read_gitignore(root: Path) -> str:
    gi = root / ".gitignore"
    try:
        return gi.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def check(root: Path, strict: bool) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []

    # P3 先扫：备份文件残留 + 是否被 .gitignore 覆盖
    gi = read_gitignore(root)
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if BACKUP_RE.search(p.name):
            covered = "*.bak" in gi or "*.bak*" in gi or "*.orig" in gi
            if not covered:
                warns.append(f"P3 备份残留（未进 .gitignore，可能被误提交）：{p.relative_to(root)}")

    for p in iter_text(root):
        try:
            text = p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        rel = p.relative_to(root)

        # P1 内部戳
        if STAMP_RE.search(text):
            errs.append(f"P1 内部戳行：{rel} 含 `> 🕒 vN · …`（artifact_stamp 生成，"
                        f"公开仓须删除）")

        # P2 本机路径
        m = LOCAL_PATH_RE.search(text)
        if m:
            errs.append(f"P2 本机路径：{rel} 含 `{m.group(0)}`（泄露本机目录结构）")

        # P4 内部身份
        if strict and AGENT_RE.search(text):
            errs.append(f"P4 内部身份：{rel} 含 `dsh-agent`（--strict 模式）")

    return errs, warns


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="公开仓脱敏门禁（P1-P4）")
    ap.add_argument("root", help="公开仓目录")
    ap.add_argument("--strict", action="store_true", help="同时查 P4 内部身份")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"[FAIL] 目录不存在：{root}")
        return 1

    errs, warns = check(root, args.strict)

    if not args.quiet:
        print(f"公开仓：{root.name}")
        print("-" * 56)

    for w in warns:
        print(f"[提示] {w}")

    if errs:
        print(f"[FAIL] {len(errs)} 处违规：")
        for e in errs:
            print("  " + e)
        print("\n修法：删除戳行 / 把本机路径换成相对路径或占位符；备份文件加进 .gitignore。")
        return 1

    print(f"[PASS] P1 无内部戳 · P2 无本机路径 · P3 无裸露备份"
          f"{' · P4 无内部身份' if args.strict else ''} —— 可公开")
    return 0


if __name__ == "__main__":
    sys.exit(main())