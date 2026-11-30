# Agent 指南（configs）

本目录是基于 XML schema + JSON 数据的最小配置工程，不依赖 Excel，纯文本即可维护。

## 硬性约定

1. **Schema 是契约**：不要为了让生成通过而擅自改类型/主键语义；应修数据或与维护者确认后再改 schema。
2. 新表必须写入 `Defines/*.xml` 的 `<table>`，否则不会被收集。
3. 数据目录与表名对应关系由 `<table input="...">` 决定：目录表示“一文件一记录”，单个 `.json` 文件表示一条记录（`mode="one"`）。
4. 分组：`c` 客户端、`s` 服务器、`e` 编辑器；表用 `group="c,s"` 声明归属。
5. 生成命令见 `gen.bat` / `gen.sh`；校验可加 `-f --strict`；给 Agent 排错加 `--errorFormat json`。
6. Luban 工具不在本目录内：脚本按「工程内 `..\Tools\Luban`」→「同级 `..\..\luban_examples\Tools\Luban`」顺序自动查找，也可以用环境变量 `LUBAN_DLL` 指定。

## 结构

- `luban.conf`：groups / targets / schemaFiles / dataDir
- `Defines/demo.xml`：枚举、结构体（bean）、表（table）定义
- `Datas/`：JSON 数据（`item/*.json` 为道具表记录，`global_config.json` 为全局配置单条记录）
- `gen.bat` / `gen.sh`：生成 Godot 产物 —— `gen/schema.gd`（全局类 `Schema`）+ `json/*.json`（数据）
- `example/cfg.gd`：最小加载示例；工程内正式实现是 `../game/core/cfg.gd`（自动加载 `Cfg`）

## Godot / GDScript

- 本工程脚本语言只有 GDScript，生成命令固定为 `-c gdscript-json -d json`。
- 产物直接落在工程内：代码 `res://configs/gen/schema.gd`（全局类 `Schema`），数据 `res://configs/json/*.json`。
- 运行时通过自动加载 `Cfg`（`res://game/core/cfg.gd`）访问：`Cfg.get_item(1001)`、`Cfg.tables.tbGlobalConfig.max_level`。
- 生成的 `Schema.CfgTables.new(loader)` 需要传入 `Callable`：入参为数据文件名（无扩展名），返回 `JSON.parse_string` 结果。
- 顶层模块 `cfg` 对应 `Schema.CfgTables`，模块 `demo` 的类前缀为 `Demo`（如 `Schema.DemoItem`、`Schema.DemoQuality`）。
- **导出必做**：Godot 4.7 不会把 `.json` 当资源导入，导出时必须在「非资源文件过滤」中加入 `*.json`，否则运行时读不到数据。
- `Datas/`、`Defines/` 只用于生成，已放 `.gdignore`，不参与 Godot 导入与导出。

## 校验

```bat
cd configs
dotnet <Luban.dll 路径> -t all -d json --conf luban.conf -f --strict --errorFormat json
```

`<Luban.dll 路径>` 与 `gen.bat` 的解析规则一致，也可走环境变量 `LUBAN_DLL`，例如：

```bat
set LUBAN_DLL=..\..\luban_examples\Tools\Luban\Luban.dll
dotnet "%LUBAN_DLL%" -t all -d json --conf luban.conf -f --strict --errorFormat json
```

## 与美术的跨目录契约

配置与美术之间只有一处硬绑定，必须成对修改：

- **物品图标文件名 = `TbItem.id`**：`assets/sprites/items/{id}.png`。改主键等于改图标文件名，两边必须一起改。
- 特例才在表里加可选 `icon` 字段覆盖文件名；不要为个别图标另建目录。
- **作物株高档 = `TbCrop.height_tiles`（建表时必含）**：`1` → 画布 16×16 / 图集 80×16，
  `2` → 画布 16×32 / 图集 80×32。该字段一处改、两处生效，同时决定美术画布高度与
  种植占用格数（`2` 时占种植格 + 上方一格），改动前必须同时确认美术与种植逻辑。
- 美术侧的目录结构、命名、尺寸、朝向、grip 约定全部在 `assets/AGENTS.md`，本文件不重复，改美术前读那一份。

## 注意事项

- 目录与文件名一经代码或配置引用就不要改：配置里存的是字符串路径，重命名不会自动更新引用。