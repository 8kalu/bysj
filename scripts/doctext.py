# -*- coding: utf-8 -*-
"""Word 97-2003 (.doc) 正文抽取：OLE2 复合文档 + FIB + 片段表(CLX/Pcdt)。

不依赖 LibreOffice；对中文 GBK/Unicode 文档均适用。
"""
from __future__ import annotations

import struct
import sys
import pathlib

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE


class Ole2:
    def __init__(self, data: bytes):
        if data[:8] != OLE_MAGIC:
            raise ValueError("not an OLE2 compound file")
        self.data = data
        self.sector_size = 1 << struct.unpack_from("<H", data, 0x1E)[0]
        self.mini_sector_size = 1 << struct.unpack_from("<H", data, 0x20)[0]
        self.num_fat = struct.unpack_from("<I", data, 0x2C)[0]
        self.first_dir = struct.unpack_from("<I", data, 0x30)[0]
        self.mini_cutoff = struct.unpack_from("<I", data, 0x38)[0]
        self.first_minifat = struct.unpack_from("<I", data, 0x3C)[0]
        self.num_minifat = struct.unpack_from("<I", data, 0x40)[0]
        self.first_difat = struct.unpack_from("<I", data, 0x44)[0]
        self.num_difat = struct.unpack_from("<I", data, 0x48)[0]
        self._load_fat()
        self._load_dir()

    # ---------- 基础读取 ----------
    def sector(self, sid: int) -> bytes:
        off = (sid + 1) * self.sector_size
        return self.data[off: off + self.sector_size]

    def _load_fat(self) -> None:
        difat = list(struct.unpack_from("<109I", self.data, 0x4C))
        sid = self.first_difat
        per = self.sector_size // 4 - 1
        guard = 0
        while sid not in (FREESECT, ENDOFCHAIN) and guard < self.num_difat + 8:
            raw = self.sector(sid)
            entries = struct.unpack_from("<%dI" % (self.sector_size // 4), raw, 0)
            difat.extend(entries[:per])
            sid = entries[per]
            guard += 1
        fat_ids = [s for s in difat if s not in (FREESECT, ENDOFCHAIN)][: self.num_fat]
        fat = []
        for fsid in fat_ids:
            raw = self.sector(fsid)
            fat.extend(struct.unpack_from("<%dI" % (self.sector_size // 4), raw, 0))
        self.fat = fat

    def chain(self, start: int) -> list[int]:
        out, sid, guard = [], start, 0
        while sid not in (FREESECT, ENDOFCHAIN) and sid < len(self.fat) and guard < 100000:
            out.append(sid)
            sid = self.fat[sid]
            guard += 1
        return out

    def read_chain(self, start: int, size: int | None = None) -> bytes:
        buf = b"".join(self.sector(s) for s in self.chain(start))
        return buf[:size] if size is not None else buf

    # ---------- 目录 ----------
    def _load_dir(self) -> None:
        raw = self.read_chain(self.first_dir)
        self.entries: list[dict] = []
        for i in range(0, len(raw), 128):
            ent = raw[i: i + 128]
            if len(ent) < 128:
                break
            name_len = struct.unpack_from("<H", ent, 0x40)[0]
            name = ent[: max(0, name_len - 2)].decode("utf-16-le", errors="ignore")
            etype = ent[0x42]
            start = struct.unpack_from("<I", ent, 0x74)[0]
            size = struct.unpack_from("<Q", ent, 0x78)[0]
            self.entries.append(
                {"name": name, "type": etype, "start": start, "size": size}
            )
        root = next((e for e in self.entries if e["type"] == 5), None)
        self.mini_stream = (
            self.read_chain(root["start"], root["size"]) if root and root["size"] else b""
        )
        self._load_minifat()

    def _load_minifat(self) -> None:
        self.minifat: list[int] = []
        sid, guard = self.first_minifat, 0
        while sid not in (FREESECT, ENDOFCHAIN) and guard < self.num_minifat + 8:
            raw = self.sector(sid)
            self.minifat.extend(struct.unpack_from("<%dI" % (self.sector_size // 4), raw, 0))
            sid = self.fat[sid] if sid < len(self.fat) else ENDOFCHAIN
            guard += 1

    def mini_chain(self, start: int) -> list[int]:
        out, sid, guard = [], start, 0
        while sid not in (FREESECT, ENDOFCHAIN) and sid < len(self.minifat) and guard < 200000:
            out.append(sid)
            sid = self.minifat[sid]
            guard += 1
        return out

    def read_stream(self, name: str) -> bytes | None:
        ent = next(
            (e for e in self.entries if e["type"] == 2 and e["name"] == name), None
        )
        if ent is None:
            return None
        if ent["size"] < self.mini_cutoff:
            ms = self.mini_sector_size
            buf = b"".join(
                self.mini_stream[s * ms: (s + 1) * ms]
                for s in self.mini_chain(ent["start"])
            )
            return buf[: ent["size"]]
        return self.read_chain(ent["start"], ent["size"])

    def names(self) -> list[str]:
        return [e["name"] for e in self.entries if e["type"] == 2]


def extract_doc_text(path: pathlib.Path) -> str:
    ole = Ole2(path.read_bytes())
    wd = ole.read_stream("WordDocument")
    if wd is None:
        raise ValueError(f"no WordDocument stream, got {ole.names()}")
    flags = struct.unpack_from("<H", wd, 0x0A)[0]
    table_name = "1Table" if (flags >> 9) & 1 else "0Table"
    table = ole.read_stream(table_name)
    if table is None:
        raise ValueError(f"missing {table_name}")

    fc_clx, lcb_clx = struct.unpack_from("<II", wd, 0x01A2)
    clx = table[fc_clx: fc_clx + lcb_clx]

    # 跳过 Prc，定位 Pcdt
    pos = 0
    plc = b""
    while pos < len(clx):
        kind = clx[pos]
        if kind == 0x01:
            cb = struct.unpack_from("<H", clx, pos + 1)[0]
            pos += 3 + cb
        elif kind == 0x02:
            lcb = struct.unpack_from("<I", clx, pos + 1)[0]
            plc = clx[pos + 5: pos + 5 + lcb]
            break
        else:
            break
    if not plc:
        raise ValueError("no piece table found")

    n = (len(plc) - 4) // 12
    cps = struct.unpack_from("<%dI" % (n + 1), plc, 0)
    pieces = []
    base = (n + 1) * 4
    for i in range(n):
        fc_raw = struct.unpack_from("<I", plc, base + i * 8 + 2)[0]
        compressed = bool(fc_raw & 0x40000000)
        fc = fc_raw & 0x3FFFFFFF
        pieces.append((cps[i], cps[i + 1], fc // 2 if compressed else fc, compressed))

    chunks = []
    for cp_start, cp_end, fc, compressed in pieces:
        count = cp_end - cp_start
        if count <= 0:
            continue
        if compressed:
            raw = wd[fc: fc + count]
            chunks.append(raw.decode("cp1252", errors="replace"))
        else:
            raw = wd[fc: fc + count * 2]
            chunks.append(raw.decode("utf-16-le", errors="replace"))
    return "".join(chunks)


CTRL = {
    "\r": "\n",
    "\x07": "\t",   # 单元格/行结束
    "\x0b": "\n",   # 手动换行
    "\x0c": "\n",   # 分页
    "\x1e": "-",    # 不间断连字符
    "\x1f": "",     # 可选连字符
    "\x13": "",     # 域开始
    "\x14": "",
    "\x15": "",
    "\x01": "",     # 图片占位
    "\x02": "",
    "\x08": "",
}


def clean(text: str) -> str:
    out = []
    for ch in text:
        if ch in CTRL:
            out.append(CTRL[ch])
        elif ord(ch) < 0x20:
            continue
        else:
            out.append(ch)
    s = "".join(out)
    lines = [ln.rstrip() for ln in s.split("\n")]
    res, blank = [], 0
    for ln in lines:
        if ln.strip():
            blank = 0
            res.append(ln)
        else:
            blank += 1
            if blank <= 1:
                res.append("")
    return "\n".join(res).strip()


def main(argv: list[str]) -> None:
    outdir = pathlib.Path(argv[1]) if len(argv) > 1 else pathlib.Path(".")
    outdir.mkdir(parents=True, exist_ok=True)
    for p in argv[2:]:
        src = pathlib.Path(p)
        text = clean(extract_doc_text(src))
        dst = outdir / (src.stem + ".txt")
        dst.write_text(text, encoding="utf-8")
        print(f"{dst}  chars={len(text)}")


if __name__ == "__main__":
    main(sys.argv)
