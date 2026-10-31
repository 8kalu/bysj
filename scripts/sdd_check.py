# -*- coding: utf-8 -*-
"""SDD 自检：检查 spec / plan / tasks 是否达到开工与收口标准。

用法：
    python scripts/sdd_check.py <spec目录>
    python scripts/sdd_check.py --list          # 列出所有需求及状态
    python scripts/sdd_check.py --all           # 检查全部需求

检查项对应 docs/sdd/README.md 的硬规则：
    G2 每条 AC 必须映射到验证
    G3 数据变更章节必须存在
    G5 tasks 全勾 + 检查通过 才能 done
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent / "erp-ai"
SPECS = PROJECT / "docs" / "sdd" / "specs"

SPEC_SECTIONS = [
    "元信息", "背景与问题", "目标", "非目标", "场景与用户故事",
    "功能需求", "数据变更", "接口变更", "权限与数据范围",
    "验收标准", "风险与回滚", "开放问题",
]
PLAN_SECTIONS = ["方案概述", "影响面", "关键设计决策", "实施步骤", "测试策略"]

VALID_STATUS = {"draft", "reviewed", "implementing", "done", "dropped"}

AC_RE = re.compile(r"^\s*-\s*\*\*AC-(\d+)\*\*(.*)$")
TASK_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s*\*\*T(\d+[a-zA-Z]?)\*\*(.*)$")
STATUS_RE = re.compile(r"\|\s*状态\s*\|\s*([A-Za-z]+)\s*\|")


class Result:
    def __init__(self, path: pathlib.Path):
        self.path = path
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    @property
    def ok(self) -> bool:
        return not self.errors


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def check_spec(path: pathlib.Path, res: Result) -> str:
    text = read(path)
    if not text:
        res.err("spec.md 缺失或为空")
        return "?"

    for section in SPEC_SECTIONS:
        if not re.search(rf"^##\s*\d+\.\s*{re.escape(section)}", text, re.M):
            res.err(f"spec 缺少章节：## … {section}")

    status_match = STATUS_RE.search(text)
    status = status_match.group(1).strip() if status_match else ""
    if not status:
        res.err("spec 元信息缺少「状态」")
    elif status not in VALID_STATUS:
        res.err(f"spec 状态非法：{status}（允许 {sorted(VALID_STATUS)}）")

    # AC 检查
    ac_total = 0
    ac_with_verify = 0
    for line in text.splitlines():
        m = AC_RE.match(line)
        if not m:
            continue
        ac_total += 1
        rest = m.group(2).strip()
        if "验证：" not in rest:
            res.err(f"AC-{m.group(1)} 缺少「验证：」标注")
            continue
        verify = rest.split("验证：", 1)[1].strip()
        if not verify or verify in ("", "-"):
            res.err(f"AC-{m.group(1)} 的验证方式为空")
        else:
            ac_with_verify += 1
        desc = rest.split("验证：", 1)[0].strip(" ｜|")
        if len(desc) < 8:
            res.warn(f"AC-{m.group(1)} 描述过短，可能不具备可验证性")

    if ac_total == 0:
        res.err("spec 里没有任何 AC（验收标准）")
    elif ac_total < 3:
        res.warn(f"只有 {ac_total} 条 AC，建议至少 3 条覆盖主流程与异常")

    if ac_total and ac_with_verify == ac_total and ac_total < 3:
        pass

    # 数据变更章节：允许写「无」，但不能是空表
    dm = re.search(r"^##\s*\d+\.\s*数据变更(.*?)(?=^##\s*\d+\.)", text, re.M | re.S)
    if dm:
        body = dm.group(1).strip()
        if len(body) < 10:
            res.warn("数据变更章节几乎为空，确认是否真的没有表结构改动")
    return status


def check_plan(path: pathlib.Path, res: Result) -> None:
    text = read(path)
    if not text:
        res.err("plan.md 缺失")
        return
    for section in PLAN_SECTIONS:
        if not re.search(rf"^##\s*\d+\.\s*{re.escape(section)}", text, re.M):
            res.err(f"plan 缺少章节：## … {section}")


def check_tasks(path: pathlib.Path, status: str, res: Result) -> tuple[int, int]:
    text = read(path)
    if not text:
        res.err("tasks.md 缺失")
        return 0, 0

    lines = text.splitlines()
    total = done = 0
    for idx, line in enumerate(lines):
        m = TASK_RE.match(line)
        if not m:
            continue
        total += 1
        if m.group(1).lower() == "x":
            done += 1
        # 该任务后续 3 行内必须有「验证：」
        window = "\n".join(lines[idx + 1: idx + 4])
        if "验证：" not in window and "验证：" not in line:
            res.err(f"T{m.group(2)} 缺少「验证：」说明")

    if total == 0:
        res.err("tasks 里没有识别到任何任务（格式：- [ ] **T1** …）")

    if status == "done":
        if done < total:
            res.err(f"状态是 done，但还有 {total - done} 个任务未勾选")
        if res.errors:
            res.err("状态是 done，但检查未通过（G5）")
    return done, total


def check_one(path: pathlib.Path) -> Result:
    res = Result(path)
    if not path.is_dir():
        res.err(f"目录不存在：{path}")
        return res
    status = check_spec(path / "spec.md", res)
    check_plan(path / "plan.md", res)
    done, total = check_tasks(path / "tasks.md", status, res)
    res.done, res.total, res.status = done, total, status  # type: ignore[attr-defined]
    return res


def print_result(res: Result) -> None:
    name = res.path.name
    status = getattr(res, "status", "?")
    done = getattr(res, "done", 0)
    total = getattr(res, "total", 0)
    head = f"[{'PASS' if res.ok else 'FAIL'}] {name}  状态={status}  任务={done}/{total}"
    print(head)
    for w in res.warnings:
        print(f"       警告: {w}")
    for e in res.errors:
        print(f"       错误: {e}")


def cmd_list() -> int:
    if not SPECS.is_dir():
        print(f"没有找到 {SPECS}")
        return 1
    dirs = sorted(p for p in SPECS.iterdir() if p.is_dir())
    if not dirs:
        print("还没有任何 SDD 需求")
        return 0
    print(f"{'编号目录':<32} {'状态':<14} {'任务':<8} 检查")
    for d in dirs:
        res = check_one(d)
        status = getattr(res, "status", "?")
        done = getattr(res, "done", 0)
        total = getattr(res, "total", 0)
        print(f"{d.name:<32} {status:<14} {f'{done}/{total}':<8} {'OK' if res.ok else 'FAIL'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="SDD 自检")
    parser.add_argument("path", nargs="?", help="spec 目录")
    parser.add_argument("--list", action="store_true", help="列出所有需求")
    parser.add_argument("--all", action="store_true", help="检查全部需求")
    args = parser.parse_args()

    if args.list:
        return cmd_list()

    if args.all:
        dirs = sorted(p for p in SPECS.iterdir() if p.is_dir()) if SPECS.is_dir() else []
        if not dirs:
            print("还没有任何 SDD 需求")
            return 0
        failed = 0
        for d in dirs:
            res = check_one(d)
            print_result(res)
            if not res.ok:
                failed += 1
        print(f"\n共 {len(dirs)} 个，失败 {failed} 个")
        return 1 if failed else 0

    if not args.path:
        parser.print_help()
        return 2

    res = check_one(pathlib.Path(args.path).resolve())
    print_result(res)
    return 0 if res.ok else 1


if __name__ == "__main__":
    sys.exit(main())
