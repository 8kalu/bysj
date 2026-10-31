# -*- coding: utf-8 -*-
"""解压毕设计划压缩包，并修复 GBK 编码的文件名。"""
import zipfile
import pathlib

SRC = pathlib.Path(r"C:\Users\zhanghan\Downloads\23级毕业论文（设计）计划.zip")
OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\thesis-plan")


def fix_name(info: zipfile.ZipInfo) -> str:
    name = info.filename
    if info.flag_bits & 0x800:  # 已标记 UTF-8
        return name
    for enc in ("gbk", "utf-8", "cp437"):
        try:
            return name.encode("cp437").decode(enc)
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return name


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    with zipfile.ZipFile(SRC) as z:
        for info in z.infolist():
            name = fix_name(info).replace("\\", "/")
            target = OUT / name
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                report.append(f"DIR\t-\t{name}")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as dst:
                dst.write(src.read())
            report.append(f"FILE\t{info.file_size}\t{name}")
    (OUT / "_listing.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
