# -*- coding: utf-8 -*-
"""导出 docx（含表格）与 xlsx 的可读文本，便于检索。"""
from __future__ import annotations

import pathlib
import sys

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook

BASE = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\thesis-plan")
OUT = BASE / "_text"
OUT.mkdir(parents=True, exist_ok=True)


def iter_block_items(parent):
    from docx.oxml.ns import qn

    body = parent.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)


def dump_docx(path: pathlib.Path) -> str:
    doc = Document(str(path))
    lines: list[str] = []
    for block in iter_block_items(doc):
        if isinstance(block, Paragraph):
            t = block.text.strip()
            if t:
                lines.append(t)
        else:
            lines.append("[表格]")
            for row in block.rows:
                cells = []
                for cell in row.cells:
                    cells.append(" ".join(cell.text.split()))
                lines.append(" | ".join(cells))
            lines.append("[/表格]")
    return "\n".join(lines)


def dump_xlsx(path: pathlib.Path) -> str:
    wb = load_workbook(str(path), data_only=True)
    out: list[str] = []
    for ws in wb.worksheets:
        out.append(f"=== 工作表: {ws.title} ({ws.max_row}行 x {ws.max_column}列) ===")
        for row in ws.iter_rows(values_only=True):
            vals = ["" if v is None else str(v).strip() for v in row]
            if any(vals):
                out.append(" | ".join(vals).rstrip(" |"))
    return "\n".join(out)


def main() -> None:
    targets = [
        BASE / "23级毕业论文（设计）" / "格子达系统学生简版操作手册.docx",
        BASE / "23级毕业论文（设计）" / "附件" / "附件2：计算机科学与技术学院毕业论文（设计）指导过程记录表.docx",
        BASE / "23级毕业论文（设计）" / "附件" / "附件1：2027届毕业论文（设计）学位授予信息表.xlsx",
        BASE / "23级毕业论文（设计）" / "1.计算机科学与技术学院历年指导毕业论文（设计）教师通讯录.xlsx",
    ]
    for p in targets:
        if not p.exists():
            print(f"MISSING {p}")
            continue
        text = dump_docx(p) if p.suffix.lower() == ".docx" else dump_xlsx(p)
        dst = OUT / (p.stem + ".txt")
        dst.write_text(text, encoding="utf-8")
        print(f"{dst}  chars={len(text)}")


if __name__ == "__main__":
    main()
