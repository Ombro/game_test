# farm_game

星露谷类 2D 像素农场游戏。Godot 4.7（Forward Plus）+ 纯 GDScript，配置表由 Luban 从 XML / JSON 生成。

当前是**框架阶段**：目录、配置管线、美术规范已就位，玩法尚未实现。

- 用 Godot 4.7 打开本目录，F5 运行（主场景 `game/main/main.tscn`，目前只打印配置内容验证链路）。
- 配置数据自 `configs/json/*.json` 读取，启动时由自动加载的 `Cfg` 装载。

## 目录结构

```text
farm_game/
├── assets/                        # 美术资源：贴图、音频、字体、着色器
│   ├── AGENTS.md                  # 资源规范：命名、尺寸、朝向、握持、导入设置
│   ├── _raw/                      # 美术源文件 aseprite/psd；带 .gdignore，不导入也不导出
│   ├── sprites/                   # 2D 位图，全部像素风
│   │   ├── characters/
│   │   │   ├── player/            # 玩家行走、工具与武器挥动，按方向分帧
│   │   │   ├── npc/               # NPC 行走与待机
│   │   │   ├── enemies/           # 3 套图 down/up/side，朝左用镜像翻转
│   │   │   └── portraits/         # 对话立绘，64×64
│   │   ├── animals/               # 牲畜与宠物动画帧
│   │   ├── crops/                 # 作物生长阶段，株高分 16×16 / 16×32 两档
│   │   ├── items/                 # 物品图标，文件名 = 配置表 id（1001.png）
│   │   ├── equipment/             # 装备本体：武器、弓（8 档 5 张）、盾
│   │   ├── projectiles/           # 弹道：箭、子弹、法术弹
│   │   ├── objects/               # 可放置物：箱子、熔炉、洒水器、栅栏
│   │   ├── buildings/             # 农舍、鸡舍、谷仓
│   │   ├── environment/           # 树、石头、杂草、水面装饰
│   │   └── effects/               # 粒子贴图：尘土、水滴、木屑
│   ├── tilesets/
│   │   ├── terrain/               # 室外地块：草地、泥土、耕地、水、悬崖
│   │   └── interiors/             # 室内地板与墙壁
│   ├── ui/
│   │   ├── panels/                # 九宫格面板底图
│   │   ├── icons/                 # 货币、按钮、状态图标（物品图标不在这）
│   │   ├── screens/               # 整屏底图：标题、背包、商店、对话框
│   │   ├── cursors/               # 光标与放置预览
│   │   └── theme/                 # Theme、StyleBoxTexture
│   ├── backgrounds/               # 整屏大图：标题、视差层、过场 CG；单边 ≤ 2048
│   ├── fonts/                     # 像素字体 .ttf/.otf 与字体资源
│   ├── audio/
│   │   ├── bgm/                   # 背景音乐 .ogg
│   │   ├── sfx/                   # 音效 .wav（短音）
│   │   └── ambience/              # 环境音与天气循环音
│   └── shaders/                   # .gdshader 与配套贴图、噪波
│
├── configs/                       # 配置表管线（Luban），纯文本维护，不依赖 Excel
│   ├── AGENTS.md                  # 配置规则与跨目录契约（图标文件名 = TbItem.id）
│   ├── Defines/demo.xml           # 表结构：enum / bean / table 定义
│   ├── Datas/                     # 原始数据，带 .gdignore
│   │   ├── item/1001.json …       # TbItem 记录，一文件一条
│   │   └── global_config.json     # TbGlobalConfig 单条记录（mode="one"）
│   ├── gen/schema.gd              # 生成产物：全局类 Schema，勿手改
│   ├── json/*.json                # 生成产物：运行时数据，勿手改
│   ├── example/cfg.gd             # 最小加载示例，未挂载
│   ├── luban.conf                 # 分组、目标、schema 与数据目录
│   └── gen.bat / gen.sh           # 生成脚本，自动查找 Luban.dll
│
├── game/                          # 场景与脚本：场景和它的专属脚本同目录
│   ├── main/                      # 唯一入口 main.tscn + main.gd，只装配不写玩法
│   ├── core/                      # 全局基础设施；cfg.gd 即 autoload Cfg
│   │   └── cfg.gd
│   ├── world/                     # 世界层：世界根 + 地图 + 玩法系统
│   │   ├── maps/                  # 地图场景：farm / town / mine
│   │   ├── interiors/             # 室内：农舍、商店、NPC 家
│   │   └── systems/               # 时间、天气、作物生长（无场景的纯逻辑）
│   ├── entities/                  # 可大量实例化的活动对象
│   │   ├── player/                # 玩家场景与脚本、控制器、状态机
│   │   ├── npc/                   # NPC 场景、日程、对话触发
│   │   ├── animals/               # 牲畜与宠物
│   │   ├── enemies/               # 敌人与 AI 状态机
│   │   ├── projectiles/           # 通用弹道场景，数据驱动
│   │   ├── crops/                 # 一个作物场景 + 数据驱动的生长阶段
│   │   └── placeables/            # 箱子、熔炉、洒水器、栅栏
│   ├── ui/
│   │   ├── hud/                   # 常驻界面：时间、金钱、工具栏、体力
│   │   ├── screens/               # 全屏面板：背包、商店、对话、暂停
│   │   └── components/            # 可复用控件：item_slot、tooltip
│   └── fx/                        # 粒子、飘字、天气表现
│
├── dev/                           # 调试与验证场景，导出时从预设中排除
├── addons/                        # 预留：第三方插件（Godot 保留名，不放自有代码）
│
├── project.godot                  # 主场景、autoload、窗口拉伸、渲染选项
├── AGENTS.md                      # 工程约束：区域边界、依赖方向、命名、拆分阈值
├── README.md                      # 本文件
├── .editorconfig                  # UTF-8、行尾 LF、文件末尾换行
├── .gitattributes                 # 按 eol=lf 归一化行尾
├── .gitignore                     # 忽略 .godot/ 与 /android/
└── icon.svg                       # 工程图标
```

几点说明：

- `game/` 下除 `main/`、`core/` 外目前只有 `.gdkeep` 空占位（git 不保存空目录），`assets/` 各子目录同样如此；`addons/` 尚未创建，属预留。
- `assets/` 不放 `.tscn` 与脚本；`game/` 不放美术源文件；表数据只放 `configs/`。
- `.godot/` 是引擎缓存，不在版本库内，可随时删除，重新打开编辑器会重建。

## 放哪的判断顺序

1. 是美术或音频产出直接派生的吗？→ `assets/`（贴图、`SpriteFrames`、`TileSet`、`Theme`、字体、音频、shader）
2. 是配置表数据或它的生成产物吗？→ `configs/`
3. 有节点结构或行为逻辑吗？→ `game/`（只服务单个场景的 `.tres` 跟着场景走）

## 配置数据流

```text
Defines/*.xml + Datas/*.json
      │  configs/gen.bat
      ▼
gen/schema.gd  +  json/*.json
      │  autoload Cfg（game/core/cfg.gd）
      ▼
Cfg.tables.tbItem / Cfg.get_item(1001)
```

改表结构的流程：改 `Defines/demo.xml` → 补全 `Datas/**/*.json` → 跑 `gen.bat` → 重启游戏或 `Cfg.reload()`。

## 相关约定

- 美术命名、尺寸、朝向与握持规范见 [assets/AGENTS.md](assets/AGENTS.md)。
- 配置管线的硬性规则（新表登记、`group` 归属、导出加 `*.json`）与跨目录契约见 [configs/AGENTS.md](configs/AGENTS.md)。
- 依赖方向、场景组织、命名与拆分阈值见 [AGENTS.md](AGENTS.md)。

## GitHub Issue 变更报告

直接在 `main` 提交和推送，在提交信息中写 Issue 编号，例如 `调整作物配置 #42`。

- 关闭 Issue 时，Action 从主干提交历史查找关联提交，发布并置顶汇总。每笔提交显示可点击的短 SHA 和提交说明。连续的关联提交也会提供 GitHub 汇总 diff 链接。
- 文件树用 🟢 新增、🟡 修改、🔴 删除标记变更类型，并用 `行` 或 `B` 区分增删行数和字节差。SVG 图片按字节统计。
- 重新打开时只取消汇总的置顶。再次关闭时，Action 在时间线末尾发布新汇总，清理旧汇总并置顶新评论。关联提交相同时复用原报告内容。
- 合并提交与第一父提交比较。重命名按旧路径删除、新路径新增统计。

工作流使用 GitHub 自带的 `GITHUB_TOKEN`。将工作流和脚本提交到默认分支后，关闭 Issue 的事件即可触发汇总。

### 本地推送检查

在仓库中运行 `git config --local core.hooksPath .githooks` 启用检查。推送到 `origin/main` 前，hook 检查这次推送所引用的 Issue。有已关闭或无法验证的 Issue 时，Git 会中止推送。

私有仓库的检查需要 GitHub Issues 读取权限。hook 使用当前环境的 `GH_TOKEN`、`GITHUB_TOKEN`，或 Git Credential Manager 中的 GitHub 登录。Git Bash 中可用 `git credential-manager github login` 登录。公开 Issue 也可匿名读取。
