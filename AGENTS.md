# Agent 指南（工程根）

星露谷类 2D 像素农场游戏。Godot 4.7（Forward Plus + Jolt Physics）、纯 GDScript，无第三方运行时库。
配置走 Luban 生成管线，美术走类型化资源目录，游戏本体走功能域目录。各块并行，互不越界。

## 区域与边界

| 区域 | 放什么 | 判定标准 |
|---|---|---|
| `assets/` | 贴图、音频、字体、着色器 | 由美术/音频产出直接派生：`.png`、`SpriteFrames`、`TileSet`、`Theme`、字体、`.ogg/.wav`、`.gdshader` |
| `configs/` | Luban schema、原始数据、生成产物 | 表数据。源在 `Defines/`、`Datas/`，产物在 `gen/schema.gd`、`json/*.json` |
| `game/` | 场景、脚本、只服务单个场景的 `.tres` | 有节点结构或行为逻辑 |
| `dev/` | 调试与验证场景 | 导出时需在导出预设中排除 |
| `tools/` | 本机工具脚本（Python，纯标准库）：原始素材同步、清单生成 | 不进导出，不被 `game/` 引用 |

硬性规则：

1. `addons/` 只放第三方插件，自己的代码不要进去。
2. 不在 `game/ui/` 下另建 `theme/`：`Theme`、`StyleBoxTexture` 是资源，归 `assets/ui/theme/`。
3. 业务代码不手写配置模型，只消费 `Schema.*` 与自动加载的 `Cfg`。
4. 每个空目录放 `.gdkeep` 占位；Godot 忽略点开头文件，不会产生导入项。
5. `assets/`、`configs/` 各有自己的 `AGENTS.md`：动手前读所在目录那一份，规范只写在对应领域文件里，不跨目录重复。
6. `tools/` 下的本机脚本统一用 Python 3 纯标准库实现，不再新增 `.bat` / `.ps1`——Windows 控制台编码与 PS 5.1 的 `$ErrorActionPreference` 都会给脚本加不必要的坑。`configs/gen.bat|gen.sh` 是 Luban 的既有入口，不在此列。

## game/ 结构

```text
game/
├── main/                   # 唯一入口：只装配，不写玩法
│   ├── main.tscn
│   └── main.gd
├── core/                   # 全局基础设施，无玩法
│   ├── cfg.gd              # autoload Cfg
│   ├── game_state.gd
│   ├── event_bus.gd
│   ├── scene_router.gd     # 地图/场景切换
│   └── save/
├── world/
│   ├── world.tscn          # 世界根：当前地图 + 玩家 + 相机 + 天气
│   ├── maps/               # farm / town / mine
│   ├── interiors/          # 农舍、商店、NPC 家
│   └── systems/            # 时间、天气、作物生长（无对应场景的纯逻辑）
├── entities/
│   ├── player/  npc/  animals/
│   ├── enemies/            # 敌人场景 + AI 状态机
│   ├── projectiles/        # 通用 projectile.tscn，弹种靠数据
│   ├── crops/              # 一个作物场景 + 数据驱动生长阶段
│   └── placeables/         # 箱子、熔炉、洒水器、栅栏
├── ui/
│   ├── hud/
│   ├── screens/            # 全屏面板：背包、商店、对话、暂停
│   └── components/         # 可复用控件：item_slot、tooltip
└── fx/                     # 粒子、飘字、天气表现
```

场景与它的专属脚本必须同目录（`player/player.tscn` + `player/player.gd`）。**不存在独立的 `scripts/` 目录**，"有场景就跟着场景走，没有场景的纯逻辑才进 `core/` 或 `world/systems/`"。

## 依赖方向（硬性）

`core/` 不得引用 `world/`、`entities/`、`ui/`、`fx/`；`entities/` 不得引用 `ui/`。
跨系统通信只用信号或 `core/event_bus.gd`；禁止 `get_node("../../Xxx")` 这类跨场景路径——改一次节点结构就会全断。

## 命名

| 对象 | 规则 | 示例 |
|---|---|---|
| 目录、文件 | `snake_case`，全小写，无空格无中文 | `crop_growth.gd` |
| 场景文件 | 与根节点语义一致，不加 `_scene` 后缀 | `player.tscn` |
| 根节点名 | `PascalCase`，与场景语义一致 | `player.tscn` 的根节点是 `Player` |
| `class_name` | `PascalCase`，一个文件一个 | `class_name Crop` |
| 常量 / 私有成员 | `UPPER_SNAKE` / `_` 前缀 | `MAX_STACK`、`_refresh()` |
| 信号 | 过去式，描述已发生的事 | `signal planted(cell)` |

节点名不要直接用类型名（`Node2D`、`Sprite2D`）——那是 Godot 的默认值，等于没命名。

## 入口与资源引用

- 唯一入口 `res://game/main/main.tscn`，对应 `project.godot` 的 `run/main_scene`。它只做装配：挂 `World` + `HUD` + 全局系统节点。
- 自动加载 `Cfg` = `res://game/core/cfg.gd`（`project.godot` 的 `[autoload]`）。
- 场景引用优先 `@export var xxx_scene: PackedScene` 让编辑器拖（`.tscn` 内部走 UID，移动场景会自动更新），或集中到一个 `preload` 常量表。不要在业务代码里散落 `load("res://game/...")` 字符串路径。
- 像素图已是全局 Nearest 过滤（`project.godot` 的 `default_texture_filter=0`），个别节点需要平滑时在节点上单独覆盖，不要改全局。

## 联动约束

- 改 `configs/Defines/*.xml` 后必须执行 `configs/gen.bat`，否则 `Schema.*` 与数据不一致。
- 物品图标路径与配置表主键绑定：`assets/sprites/items/{id}.png` ↔ `TbItem.id`。改主键等于改图标文件名。
- 美术命名、尺寸、朝向与握持约定见 `assets/AGENTS.md`；配置管线约定见 `configs/AGENTS.md`。
- `assets/_raw/` 的原始素材存在 B2（bucket `farm-game-raw`，前缀 `raw/`），不进 git。改动后跑 `python tools/raw_sync.py push` 并重新生成 `assets/raw_manifest.json`，清单与代码同批提交。
- `tools/rclone.conf` 含 B2 明文密钥并随仓库提交；仓库转公开或引入外部协作者前，先轮换该 key 再更新文件。
- 导出前检查两项：`*.json` 加入「非资源文件过滤」，`dev/` 排除。

## 拆分阈值

- 单目录超过约 15 个文件再分一层，嵌套不超过 4 层。
- 不为季节、天气、昼夜建场景变体——那是 TileSet 与数据的事。
- 不提前细分 `entities/crops/{vegetables,fruits}/`，等真的挤了再拆。

## 现状

`game/main/main.gd` 目前仍是最小验证场景（启动时打印配置内容），接入正式玩法后可删除。除 `game/main/` 与 `game/core/` 外，`game/` 下各目录均为 `.gdkeep` 占位。