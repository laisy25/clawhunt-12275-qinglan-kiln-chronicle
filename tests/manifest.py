#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一窑青花 · 交付包文件清单（evidence/MANIFEST.sha256）的生成与校验。

用法（包根）：
    python tests/manifest.py            # 重写 evidence/MANIFEST.sha256
    python tests/manifest.py --check    # 校验清单与当前磁盘一致

清单覆盖包内除 .git / 缓存 / 本清单自身以外的全部文件；每行 `<sha256>  <相对路径>`（LF）。
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "evidence" / "MANIFEST.sha256"
IGNORE_PARTS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "tmp"}


def iter_files():
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in IGNORE_PARTS for part in rel.parts):
            continue
        if rel.as_posix() == "evidence/MANIFEST.sha256":
            continue
        if path.suffix == ".pyc":
            continue
        yield rel.as_posix(), path


def render() -> tuple[str, int]:
    lines = []
    for rel, path in iter_files():
        lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel}")
    return "\n".join(lines) + "\n", len(lines)


def main() -> int:
    text, count = render()
    if "--check" in sys.argv:
        if not TARGET.is_file():
            print("[fail] 缺少 evidence/MANIFEST.sha256")
            return 1
        if TARGET.read_text(encoding="utf-8") == text:
            print(f"[ok] MANIFEST.sha256 与磁盘一致（{count} 个文件）")
            return 0
        print("[fail] MANIFEST.sha256 与磁盘不一致；请重跑 python tests/manifest.py")
        return 1
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(text.encode("utf-8"))
    print(f"[ok] 已写入 evidence/MANIFEST.sha256（{count} 个文件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
