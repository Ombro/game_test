@echo off
rem 本工程脚本语言只有 GDScript，因此直接生成为 Godot 可读取的格式：
rem   gen/schema.gd -> 全局类 Schema（表结构的 GDScript 类，Godot 自动扫描）
rem   json/*.json   -> 数据文件，运行时由 res://game/core/cfg.gd（Cfg 自动加载）读取
rem 固定到脚本所在目录，避免双击/从其他目录调用时相对路径失效
cd /d "%~dp0"

rem Luban 工具优先取工程内 Tools（..\Tools\Luban），否则回退到同级 luban_examples
rem 也可以先设置环境变量 LUBAN_DLL 显式指定（已设置时不覆盖）
if not defined LUBAN_DLL set "LUBAN_DLL=%~dp0..\Tools\Luban\Luban.dll"
if not exist "%LUBAN_DLL%" set "LUBAN_DLL=%~dp0..\..\luban_examples\Tools\Luban\Luban.dll"
if not exist "%LUBAN_DLL%" (
    echo [ERROR] Luban.dll not found - put Luban at ..\Tools\Luban or set LUBAN_DLL env var
    pause
    exit /b 1
)

dotnet "%LUBAN_DLL%" ^
    -t all ^
    -c gdscript-json ^
    -d json ^
    --conf luban.conf ^
    -x outputCodeDir=gen ^
    -x outputDataDir=json

pause