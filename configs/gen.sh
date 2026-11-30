#!/bin/bash
set -e

# 本工程脚本语言只有 GDScript，因此直接生成为 Godot 可读取的格式：
#   gen/schema.gd -> 全局类 Schema（表结构的 GDScript 类，Godot 自动扫描）
#   json/*.json   -> 数据文件，运行时由 res://game/core/cfg.gd（Cfg 自动加载）读取

# 固定到脚本所在目录，避免从其他目录调用时相对路径失效
cd "$(dirname "$0")"

# Luban 工具优先取工程内 Tools（../Tools/Luban），否则回退到同级 luban_examples
# 也可以用环境变量 LUBAN_DLL 显式指定
LUBAN_DLL="${LUBAN_DLL:-../Tools/Luban/Luban.dll}"
if [ ! -f "$LUBAN_DLL" ]; then
    LUBAN_DLL="../../luban_examples/Tools/Luban/Luban.dll"
fi
if [ ! -f "$LUBAN_DLL" ]; then
    echo "[ERROR] 找不到 Luban.dll，请把 Luban 工具放到 ../Tools/Luban 或设置 LUBAN_DLL 环境变量" >&2
    exit 1
fi

dotnet "$LUBAN_DLL" \
    -t all \
    -c gdscript-json \
    -d json \
    --conf luban.conf \
    -x outputCodeDir=gen \
    -x outputDataDir=json