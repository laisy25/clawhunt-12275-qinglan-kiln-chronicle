#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨题包逐文件 SHA-256 去重比对（一窑青花 · #12275）。

用法（包根）：
    python tests/cross_check.py                          # 自动扫 ../clawhunt-*（不含本包）
    python tests/cross_check.py --out evidence/cross-check.txt
    python tests/cross_check.py ../clawhunt-12277 ../clawhunt-12278

口径：
  - 只比较文件内容（相对路径 + SHA-256）；.git / 缓存 / 临时目录不参与。
  - 相对路径与哈希都相同才计为「逐字节相同」；>0 需人工复核，语义近似由验收方判断。
  - 无同批题包时（fresh clone 独立环境）输出 0 identical，不报错。
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORE_PARTS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "tmp"}


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in IGNORE_PARTS for part in rel.parts):
            continue
        if rel.as_posix() == "evidence/MANIFEST.sha256":
            continue
        yield rel.as_posix(), path


def digest(root: Path):
    out = {}
    for rel, path in iter_files(root):
        out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="跨题包逐文件 SHA-256 去重比对")
    ap.add_argument("--out", default="", help="同时写入结果文件（UTF-8 / LF）")
    ap.add_argument("siblings", nargs="*", help="同批题包目录；省略则自动扫 ../clawhunt-*")
    args = ap.parse_args()
    mine = digest(ROOT)
    if args.siblings:
        dirs = [Path(s).resolve() for s in args.siblings]
    else:
        dirs = sorted(p for p in (Path(x).resolve() for x in glob.glob(str(ROOT.parent / "clawhunt-*"))) if p.is_dir())
    dirs = [d for d in dirs if d != ROOT.resolve() and d.name != ROOT.name]
    lines = []
    lines.append("cross-check · 一窑青花 #12275 · 逐文件 SHA-256")
    lines.append("本包文件数：%d（不含 .git / 缓存 / MANIFEST）" % len(mine))
    lines.append("同批题包数：%d" % len(dirs))
    lines.append("口径：相对路径 + SHA-256 同时相同才计为逐字节相同；>0 需人工复核。")
    lines.append("")
    total_same = 0
    for d in dirs:
        theirs = digest(d)
        same = sorted(rel for rel in (set(mine) & set(theirs)) if mine[rel] == theirs[rel])
        total_same += len(same)
        lines.append("- %s  files=%d  identical=%d%s" % (d.name, len(theirs), len(same), ("  " + ", ".join(same)) if same else ""))
    lines.append("")
    lines.append("RESULT: %d identical files across %d sibling packages (this package files=%d)" % (total_same, len(dirs), len(mine)))
    text = "\n".join(lines) + "\n"
    if args.out:
        p = Path(args.out)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    print(text)
    return 0 if total_same == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
