"""把 assets/_raw 与 Backblaze B2 上的 bucket 同步。

原始素材（aseprite / psd / ai、AI 生成的高分辨率中间图、音频母带）不进 git，
只存在 B2。这个脚本是搬运它们的唯一通道。

动作：
    diff    预演 push，只显示会上传什么
    push    上传本地文件，默认不删除远端任何东西
    pull    把远端拉回 assets/_raw，不删除本地任何东西
    size    打印本地与远端的字节数
    mirror  严格镜像，删除远端多余文件（要求 bucket 已开 File Versioning）

默认只增不删是刻意设计：本地清理中间文件不该抹掉源文件的远端历史。

用法：
    python tools/raw_sync.py diff
    python tools/raw_sync.py push
    python tools/raw_sync.py pull --bucket farm-game-raw
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "assets" / "_raw"

# 仓库内自带一份 rclone 配置，clone 下来不用在本机重配。它含明文密钥，是刻意
# 选择的结果，代价与轮换要求见 assets/AGENTS.md「原始素材（_raw/）」。
REPO_CONF = REPO_ROOT / "tools" / "rclone.conf"

# 各动作共用。--transfers/--checkers 按高延迟的美西区域调过；.gdignore 是给
# Godot 用的本地占位文件，没必要传。
COMMON = (
    "--transfers", "8",
    "--checkers", "16",
    "--b2-chunk-size", "96M",
    "--exclude", ".gdignore",
    "--stats", "5s",
    "--stats-one-line",
)


def die(message: str) -> NoReturn:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def require_rclone() -> None:
    if shutil.which("rclone") is None:
        die("rclone not found. Install it first: winget install Rclone.Rclone")


def require_raw_dir() -> None:
    if not RAW_DIR.is_dir():
        die(f"missing directory: {RAW_DIR}")


def local_bytes() -> int:
    total = 0
    for path in RAW_DIR.rglob("*"):
        if path.is_file() and path.name != ".gdignore":
            total += path.stat().st_size
    return total


def rclone(*args: str) -> int:
    cmd = ["rclone"]
    if REPO_CONF.is_file():
        cmd.extend(["--config", str(REPO_CONF)])
    cmd.extend(args)
    # 打印等价的命令行，出问题时可以直接复制到终端复现
    print("$ " + " ".join(cmd))
    return subprocess.call(cmd)


def run(action: str, target: str) -> int:
    if action == "size":
        print(f"local  {local_bytes():>14,} bytes")
        return rclone("size", target, "--json")

    if action == "diff":
        print("dry run, nothing will be uploaded")
        return rclone("copy", str(RAW_DIR), target, *COMMON, "--dry-run", "--progress")

    if action == "push":
        code = rclone("copy", str(RAW_DIR), target, *COMMON, "--progress")
        if code == 0:
            print("push done. refresh the manifest: python tools/raw_manifest.py")
        return code

    if action == "pull":
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        code = rclone("copy", target, str(RAW_DIR), *COMMON, "--progress")
        if code == 0:
            print("pull done. local-only files were kept.")
        return code

    if action == "mirror":
        print("MIRROR mode: remote-only files will be deleted")
        print("requires bucket file versioning to be enabled")
        return rclone("sync", str(RAW_DIR), target, *COMMON, "--progress")

    die(f"unknown action: {action}")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="raw_sync.py",
        description="Sync assets/_raw with the Backblaze B2 bucket.",
        epilog="push/mirror upload, pull downloads, nothing runs without an explicit action.",
    )
    parser.add_argument(
        "action",
        nargs="?",
        default="diff",
        choices=("diff", "push", "pull", "size", "mirror"),
        help="what to do (default: diff)",
    )
    parser.add_argument("--remote", default="b2", help="rclone remote name (default: b2)")
    parser.add_argument("--bucket", default="farm-game-raw", help="B2 bucket (default: farm-game-raw)")
    parser.add_argument("--prefix", default="raw", help="key prefix inside the bucket (default: raw)")
    args = parser.parse_args(argv)

    require_rclone()
    if args.action != "pull":
        require_raw_dir()

    target = f"{args.remote}:{args.bucket}/{args.prefix}"
    print(f"local : {RAW_DIR}")
    print(f"remote: {target}")

    return run(args.action, target)


if __name__ == "__main__":
    raise SystemExit(main())