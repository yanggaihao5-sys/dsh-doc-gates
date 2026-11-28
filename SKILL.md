---
name: dsh-doc-gates
description: Six deterministic gates for documents that agents edit — public-repo cleanliness (internal stamps / local paths / backup residue), markdown table structure, experiment verdict anchors, doc size limits, pre-edit target uniqueness, ledger ID allocation. Stdlib-only Python with 31 selftest cases. 触发词：表格坏了、markdown 表格检查、公开仓脱敏、戳行泄漏、文档太大、台账编号、编辑前唯一性、判据锚点、doc gates、check_md_tables、check_public_clean、check_doc_size、check_anchor、check_edit_target、next_id。
whenToUse: 编辑或发布文档前后；公开仓 push 前跑脱敏门禁；实验判读前校验锚点；台账编号分配；带表格/大文档/状态文件的仓库做 CI 前置检查。
---

# dsh-doc-gates（技能包）

六个「agent 编辑文档」的确定性门禁。每个脚本只做一件事，退出码 `0` = 干净、`1` = 违规，
可当 CI 关卡或提交前钩子用。

| 脚本 | 规则 | 触发场景 |
|---|---|---|
| `scripts/check_public_clean.py <repo>` | P1 内部戳行 · P2 本机绝对路径 · P3 备份残留 · P4 内部身份（`--strict`） | 公开仓 push 前 |
| `scripts/check_md_tables.py <dir或文件>` | T1 行尾缺竖线 · T2 列数不一致 · T3 对齐行缺失 | 编辑含表格的文档后 |
| `scripts/check_anchor.py <anchors.json>` | 缺 CTRL / 跨日锚点 / 缺阈值 / 缺 MDE / guard 不满足 | 实验判读前 |
| `scripts/check_doc_size.py <dir>` | D1 超 64 KB · D2 缺索引 · D3 状态文件超 120 行 · D4 现行文档混归档 | 文档规模巡检 |
| `scripts/check_edit_target.py <file> "<串>"` | 目标串出现 0 次或多于 1 次 ⇒ 不安全 | 大编辑前 1 秒预检 |
| `scripts/next_id.py <ledger> [--claim N]` | 分配下一个台账编号（如 C-285 → C-290） | 台账新增条目前 |

## 使用协议

1. **公开仓发布前**：`python scripts/check_public_clean.py <repo> --strict`，必须退出码 0。
2. **编辑有表格的文档后**：`python scripts/check_md_tables.py <文件>`，T1/T2 必须为 0。
3. **实验判读前**：把判据写成 `anchors.json`（结构见脚本 docstring），跑 `check_anchor.py`——
   「同日 CTRL / 冷启作废 / MDE 够不够」从记性变成检查。
4. **编辑前**：`check_edit_target.py` 数一下目标串，0/多 ⇒ 换更长的唯一片段。
5. **台账编号**：用 `next_id.py` 分配，别手写。

## 自测

```bash
for t in scripts/*_selftest.py scripts/tools3_selftest.py; do python "$t"; done
```

31 例全部自建临时目录、断言规则触发、自动清理；无网络、无第三方依赖。

非官方社区项目，与 DeepSeek 无隶属关系。
