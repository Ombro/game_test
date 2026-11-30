"""由本地 assets/_raw 生成 assets/raw_manifest.json。

assets/_raw 被 git 忽略，仓库里因此没有"某个 commit 是基于哪些源文件产出的"
记录。这份清单把记录补回来：每个原始文件的路径、大小、sha1，加上当前 commit。
改完原始素材后，把它和消费派生资源的代码一起提交。

清单从**本地目录**扫描生成，不需要联网，所以它描述的正是下一次 push 会传的内容。

用法：
    python tools/raw_manifest.py
    python tools/raw_manifest.py --out assets/raw_manifest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "assets" / "_raw"
DEFAULT_OUT = REPO_ROOT / "assets" / "raw_manifest.json"

# 大文件按块读，避免一次性吃进内存
CHUNK = 1 << 20


def sha1_of(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def current_commit() -> str:
    """取短 commit；首个 commit 之前 git 会报错，此时退回 uncommitted。"""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return "uncommitted"
    if result.returncode != 0:
        return "uncommitted"
    return result.stdout.strip() or "uncommitted"


def build_manifest(remote: str, bucket: str, prefix: str) -> dict:
    files = sorted(
        path
        for path in RAW_DIR.rglob("*")
        if path.is_file() and path.name != ".gdignore"
    )

    entries = []
    total = 0
    for path in files:
        size = path.stat().st_size
        entries.append(
            {
                "path": path.relative_to(RAW_DIR).as_posix(),
                "size": size,
                "sha1": sha1_of(path),
            }
        )
        total += size

    return {
        "remote": f"{remote}:{bucket}/{prefix}",
        "git_commit": current_commit(),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "file_count": len(entries),
        "total_bytes": total,
        "files": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="raw_manifest.py",
        description="Generate assets/raw_manifest.json from the local assets/_raw tree.",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output path")
    parser.add_argument("--remote", default="b2", help="rclone remote name (default: b2)")
    parser.add_argument("--bucket", default="farm-game-raw", help="B2 bucket (default: farm-game-raw)")
    parser.add_argument("--prefix", default="raw", help="key prefix inside the bucket (default: raw)")
    args = parser.parse_args(argv)

    if not RAW_DIR.is_dir():
        print(f"error: missing directory: {RAW_DIR}", file=sys.stderr)
        return 1

    manifest = build_manifest(args.remote, args.bucket, args.prefix)

    # 显式 UTF-8 无 BOM + LF：PowerShell 的 Out-File 会带 BOM，Python 不会
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")

    # 自检：写出去的必须能读回来，且 files 始终是列表而不是单个对象
    parsed = json.loads(args.out.read_text(encoding="utf-8"))
    if parsed["file_count"] != manifest["file_count"] or not isinstance(parsed["files"], list):
        print("error: manifest self-check failed", file=sys.stderr)
        return 1

    print(f"wrote {args.out}")
    print(
        "files={0}  bytes={1:,}  commit={2}".format(
            manifest["file_count"], manifest["total_bytes"], manifest["git_commit"]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())