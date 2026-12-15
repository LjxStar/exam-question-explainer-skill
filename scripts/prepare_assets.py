#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把题目配图复制到 Markdown 同级的 .assets 目录，并输出去重后的相对路径清单。

用法:
    python prepare_assets.py --md "<输出.md>" --image "<图片1>" --image "<图片2>"

输出为 UTF-8 JSON，可直接据此编写 ![...](markdown_path)。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".avif"}
FIG_RE = re.compile(r"^fig-(\d+)\.([A-Za-z0-9]+)$")
UNSAFE_LINK_CHARS = set(' %()<>#?[]\\^`{|}"\':;&+,')


def configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def encode_markdown_path(relative: str) -> str:
    """保留中文等非 ASCII 字符，只转义会破坏 Markdown 链接的 ASCII 字符。"""
    normalized = relative.replace("\\", "/")
    result = []
    for char in normalized:
        if char in UNSAFE_LINK_CHARS or ord(char) < 32:
            result.append(quote(char, safe=""))
        else:
            result.append(char)
    return "".join(result)


def fail(message: str, code: int = 2):
    print(f"错误：{message}", file=sys.stderr)
    sys.exit(code)


def main():
    configure_stdout()
    parser = argparse.ArgumentParser(description="复制题目配图并生成 Markdown 相对路径清单")
    parser.add_argument("--md", required=True, help="最终输出的 Markdown 文件路径")
    parser.add_argument(
        "--image",
        action="append",
        required=True,
        help="原始图片路径，可重复传入以复制多张图片",
    )
    args = parser.parse_args()

    md_path = Path(args.md).expanduser().resolve()
    sources = [Path(item).expanduser().resolve() for item in args.image]

    if not md_path.name:
        fail("输出 Markdown 路径无效")
    for source in sources:
        if not source.is_file():
            fail(f"图片不存在或不是文件：{source}")
        if source.suffix.lower() not in ALLOWED_EXTENSIONS:
            allowed = "、".join(sorted(ALLOWED_EXTENSIONS))
            fail(f"不支持的图片格式 {source.suffix or '（无扩展名）'}：{source}；支持 {allowed}")
        if source.stat().st_size == 0:
            fail(f"图片文件为空：{source}")

    asset_dir = md_path.parent / f"{md_path.stem}.assets"
    try:
        asset_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        fail(f"无法创建素材目录 {asset_dir}：{exc}")

    # 复用目录中已有的同名哈希图片，避免重复复制或覆盖旧图
    by_hash = {}
    next_index = 1
    try:
        for existing in sorted(asset_dir.iterdir()):
            if not existing.is_file():
                continue
            match = FIG_RE.match(existing.name)
            if not match:
                continue
            next_index = max(next_index, int(match.group(1)) + 1)
            by_hash.setdefault(sha256_of(existing), existing.name)
    except OSError as exc:
        fail(f"无法读取素材目录 {asset_dir}：{exc}")

    images = []
    for source in sources:
        try:
            digest = sha256_of(source)
            size = source.stat().st_size
        except OSError as exc:
            fail(f"无法读取图片 {source}：{exc}")

        if digest in by_hash:
            filename = by_hash[digest]
            reused = True
        else:
            filename = f"fig-{next_index:02d}{source.suffix.lower()}"
            destination = asset_dir / filename
            try:
                shutil.copy2(source, destination)
            except OSError as exc:
                fail(f"无法复制图片 {source} 到 {destination}：{exc}")
            by_hash[digest] = filename
            next_index += 1
            reused = False

        images.append(
            {
                "source": str(source),
                "file": filename,
                "markdown_path": encode_markdown_path(f"{asset_dir.name}/{filename}"),
                "sha256": digest,
                "bytes": size,
                "reused": reused,
            }
        )

    payload = {
        "markdown": str(md_path),
        "asset_dir": str(asset_dir),
        "images": images,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
