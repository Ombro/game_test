# Agent 指南（assets）

本目录放全部美术与音频资源，以及由美术派生的资源（`SpriteFrames`、`TileSet`、`Theme`、`AtlasTexture`）。
动手前先对照「尺寸标准」与「朝向与瞄准」两节；与配置表唯一的硬绑定是**物品图标文件名 = `TbItem.id`**。

## 目录结构

```text
assets/
├── _raw/                        # 放 .gdignore 且被 git 忽略：aseprite/psd/ai 源文件，走 B2
├── raw_manifest.json            # 原始素材清单（进 git）：路径 + sha1 + 产出它的 commit
├── sprites/
│   ├── characters/player|npc|enemies|portraits
│   ├── animals/  crops/  items/  objects/  buildings/  environment/  effects/
│   ├── equipment/                # 装备本体（世界尺寸），图标在 items/
│   └── projectiles/              # 弹道：箭、子弹、法术弹
├── tilesets/terrain|interiors    # 图集；TileSet 资源放 tilesets/*.tres
├── ui/panels|icons|screens|cursors|theme
├── backgrounds/                  # 整屏大图：标题、视差层、过场；单边 ≤ 2048
├── fonts/
├── audio/bgm|sfx|ambience/
└── shaders/
```

- 一级按**资源类型**划分（同类导入设置一致，便于批量处理），二级才按游戏系统划分。
- `assets/` 只放美术资源与由美术派生的资源（`SpriteFrames`、`TileSet`、`Theme`、`AtlasTexture`）；`.tscn` 场景放 `game/`。
- 每个叶子目录的 `.gdkeep` 是 git 占位文件；Godot 忽略点开头的文件，不会产生导入项。
- 唯一允许按主题再分一层的是 `sprites/environment/`（`farm/ town/ mine/`），其余目录不按主题拆分。

## 原始素材（_raw/）

`_raw/` 存 aseprite / psd / ai 源文件、AI 生成的高分辨率中间图和音频母带。**它不进 git**：`_raw/.gdignore` 让 Godot 跳过整棵子树，`.gitignore` 里的 `/assets/_raw/` 让 git 跳过它，两套忽略机制互不替代。

- 异地存储：Backblaze B2，bucket `farm-game-raw`，前缀 `raw/`。区域在 B2 账号创建时选定、之后不可更改，以控制台 bucket 详情为准。
- 凭据：`tools/rclone.conf` 随仓库提交，`raw_sync.py` 会自动给它加 `--config`，clone 后不必在本机重配 rclone。**该文件是明文 `keyID` / `applicationKey`**，属于私有仓库下的有意选择——仓库转公开、拉外部协作者、或任何截图/日志外泄之前，必须去 B2 控制台作废该 key 重建，再同步更新这个文件。
- 本机 ↔ B2 只有一条通道 `python tools/raw_sync.py`：`diff` 预演、`push` 上传、`pull` 拉回、`size` 查量、`mirror` 严格镜像。
  - `push` 默认**只增不删**，本地清理中间文件不会抹掉远端历史。
  - `mirror` 才删除远端多余文件。B2 的版本保留是内建的（删除只是把对象标记为隐藏，旧版本仍在），只需确认 Lifecycle 里没有设过短的自动清理。
- 版本锚定：`python tools/raw_manifest.py` 扫描本地 `_raw` 生成 `assets/raw_manifest.json`（路径 + size + sha1 + 当前 commit），**该清单进 git**。改过原始素材后，`push` 与重生成清单要同批提交，否则清单指向的内容和仓库对不上。
- 派生义务：`_raw/` 里每个源文件都必须能重新导出成 `sprites|audio` 下的运行时资源。反过来，**运行时资源必须在 git 里**——它被 `.tscn` / `SpriteFrames` 直接引用，缺了 clone 下来就红叉。
- 单个运行时文件接近 50MB（多为未压缩 wav）时先转格式（`.ogg`）再入库，不引入 Git LFS 来掩盖体积问题。

## 命名规范

- 全小写 `snake_case`，禁止空格、中文与大写字母。
- 精灵图集：`{系统}_{对象}_{方向|阶段}_{序号}.png`，序号两位补零。
  - `player_walk_down_00.png`、`player_tool_watering_side_02.png`
  - `npc_abigail_walk_side_01.png`、`crop_pumpkin_stage3.png`
- 方向词只用 `up / down / side`；`side` 只存朝右，朝左一律运行时 `flip_h`，不存在 `*_left` 动画或文件。生长阶段用 `stage0..stageN`（`stage0` 为播种）。
- 一个对象一张横向排帧的 sprite sheet；配套 `SpriteFrames` / `TileSet` 与贴图同目录同名（`.tres`）。
- 物品图标：`assets/sprites/items/{id}.png`，`{id}` 即 `TbItem.id`（如 `1001.png`）；特例才在表里加可选 `icon` 字段覆盖。
- 音效 `sfx_{对象}_{动作}.wav`，音乐 `bgm_{场景}.ogg`，环境音 `amb_{场景}.ogg`。
- 敌人：`enemy_{对象}_{动作}_{方向}_{序号}.png`。
- 装备本体：`weapon_{材质}_{对象}.png`、`tool_{对象}.png`、`shield_{材质}.png`；16×16 图标仍在 `sprites/items/{id}.png`。
- 弹道：`proj_{对象}_{状态}_{序号}.png`，状态用 `fly / hit`。

## 尺寸标准

- 地块基准：**16×16**，全项目唯一基准；改基准需同步 TileSet、角色高度与本文件。
- 角色：单帧 16×32，脚底对齐格子底边；行走 4 方向 × 4 帧 = 64×128 图集，工具动作单独出图集。
- 作物按株高分两档，档位由 `TbCrop.height_tiles` 决定，不按作物名硬编码：
  - **1 格高**：单阶段 16×16，横向 `stage0..stage4` 共 **80×16**
  - **2 格高**：单阶段 16×32，横向 `stage0..stage4` 共 **80×32**
  - 两档的阶段数、命名与图集排布完全相同，只有画布高度不同。
- 物品与 UI 图标 16×16；对话立绘 64×64；九宫格面板边框 4px 或 8px。
- 只允许整数倍缩放（2x/3x/4x），禁止非整数拉伸；像素图导入过滤统一 Nearest。
- 工程侧需保证 `project.godot` 中 `rendering/textures/canvas_textures/default_texture_filter=0`（Nearest），否则像素图会被线性插值糊掉。
- 美术按 1x 原始分辨率交付，放大交给引擎的拉伸模式，不要在源文件里预先放大。

## 作物（crops/）

### 株高两档

地块基准 16×16，但作物不一定只占一格。档位读 `TbCrop.height_tiles`，美术侧不按作物名硬编码。

| `height_tiles` | 单阶段画布 | 图集（5 阶段） | 代表作物 |
|---|---|---|---|
| `1` | 16×16 | 80×16 | 萝卜、土豆、草莓、蓝莓丛 |
| `2` | 16×32 | 80×32 | 玉米、向日葵、番茄、豆角等藤架类 |

判定只有一条：**成熟时的可视范围是否超出一格**。纵向拔高的（玉米、藤架类）向上加高；
横向铺开的（南瓜、西瓜）也归 2 格高，由图集上半格容纳扩散部分。两者统一到两档里，
不为「宽 2 格」另开第三档——否则图集尺寸会随作物一路发散，收益远低于维护成本。

### 统一画布，底部对齐

同一作物的 `stage0..stage4` 必须共用同一张画布，即使 `stage0` 只有几个像素。

`SpriteFrames` 不强制各帧尺寸一致，但混用会让每帧的居中基准变化，播放时整株上下跳。
内容一律**底部对齐**画布底边向上生长，不要为早期阶段裁成更小的图。

节点侧对应：作物场景根节点放在种植格底部中心，`Sprite2D.centered = true`、
`offset.y = -帧高 / 2`（1 格高 `-8`，2 格高 `-16`）。纹理向上铺开，排序基准仍落在底部格。

### 遮挡与排序

2 格高作物的可视范围向上多占一格，**排序锚点必须在底部**，否则会出现"玩家站在作物后面
却被作物盖住半身"。作物与玩家、NPC、可放置物放进同一个 `y_sort_enabled` 的父节点：
玩家 y 更大（更靠下）时盖住作物，更小时被作物盖住。这与「背身置于身后」同属一条规则——
**排序看脚底，不看图像中心**。

### 占用格

`height_tiles = 2` 同时决定美术画布和逻辑占用（种植格 + 上方一格），两边必须一起改：

- 美术：画布 16×32、图集 80×32
- 逻辑：上方一格不可重复种植、不可放置物件

交互与收获判定用**底部格**，不用可视矩形的中心。

## 战斗资源（equipment / projectiles / enemies）

同一个"武器"在不同环节是不同资源，别混：

| 资源 | 目录 | 尺寸 | 说明 |
|---|---|---|---|
| 物品图标 | `sprites/items/{id}.png` | 16×16 | 武器在配置里就是 `TbItem` 的一行，图标跟 id 走，**不另建武器图标目录** |
| 装备本体 | `sprites/equipment/` | 16×16 ~ 32×16 | 挂在角色手上的世界尺寸贴图；工具挥动帧仍烘焙进 `characters/player/` |
| 弹道 | `sprites/projectiles/` | 8×8 ~ 16×16 | 会被实例化、有碰撞与生命周期；纯装饰粒子在 `effects/` |
| 敌人 | `sprites/characters/enemies/` | 小怪 16×16、精英 32×32、Boss 32×48 | 帧格与玩家一致，脚底对齐格子底边 |

朝向统一 **4 向**（玩家、敌人、精英、Boss 一律），美术只出 `down / up / side` 三套：

- 朝左由运行时 `flip_h` 得出，美术量省 25%；`SpriteFrames` 里不存在 `*_left` 动画。
- 对称体（史莱姆、蜂群）可再省一层：`up` 与 `down` 共用一套，靠轻微缩放做呼吸。
- `SpriteFrames` 允许缺方向动画；播放时用 `has_animation()` 回退到 `side` + 翻转，美术可分批交付。
- 移动用连续向量，动画朝向按最近方向吸附；命中盒由 `facing` 枚举算，不依赖帧数，所以只有 2 向的怪也能 4 向扑击。
- `facing` 存 `int`：`DOWN=0 / UP=1 / LEFT=2 / RIGHT=3`；将来追加斜向值时只是追加，不动旧存档。

为什么不做 8 向：农场操作全部格子对齐，4 向与"面向哪一格"是 1:1 映射，斜向会让挥镐/浇水/放置的目标格子变得不确定；16×16 单帧的斜向与正向差异肉眼几乎不可辨。星露谷、地心护核者的角色身体同样只有 4 向。

升级门槛（两条都满足才考虑）：单帧 **≥ 32×32** 且存在**斜向冲刺/绕圈机动**的战斗设计。即使满足，也先试"部件旋转"（Boss 的手臂、武器做成独立节点绕身体转），而不是加一整轮方向图集。

代码侧对应：`game/entities/enemies/`（一怪一场景 + AI 状态机）、`game/entities/projectiles/`（**一个**通用 `projectile.tscn`，弹种靠 `TbProjectile` 数据）、`game/world/systems/`（伤害结算与命中判定）。**不建 `game/entities/weapons/`**——武器是物品与数据，不是场景分支。

## 敌人武器与握持（grip）

先判一件事：**这只怪会不会在运行时换武器**。

| 情况 | 做法 | 代价 |
|---|---|---|
| 小怪，武器固定 | 把武器直接画进身体图集（烘焙） | 一种怪一套图；没有锚点、遮挡问题 |
| 精英，1~2 阶段切换 | **分层**：身体图集 + 武器独立 Sprite | 多一套 grip 动作集 |
| Boss，阶段切换 | 分层，允许阶段专用动画 | 可接受专用图集 |

**设计上要收窄，别让小怪也能换**：小怪固定武器，只有精英在两阶段之间换（血量过半切弓），Boss 把换武器当成阶段标志。这样真正需要 grip 分层的只有少数几种怪。

武器按**持握类型**归类，不按武器归类——同 grip 的武器共用攻击动作，`walk_*` 所有 grip 共用：

| grip class | 覆盖武器 | 需要的动作 | 武器层尺寸 |
|---|---|---|---|
| `melee_1h` | 棍、剑、斧、锤 | 走 + 单手挥砍 4 帧 × 3 向 | 3 张/把（down / up / side） |
| `bow_2h` | 短弓、长弓 | 走 + 举弓/满弓/放弦 5 帧 × 3 向 | 8 档 5 张，按 `aim_dir` |
| `thrown` | 石头、飞刀 | 走 + 投掷 3 帧 × 3 向 | 1~3 张 |
| `none` | 空手 | 走 + 挥拳 | 无 |

`SpriteFrames` 命名：行走用 `walk_*`（各 grip 共用），攻击带 grip 前缀 `attack_melee_*` / `attack_bow_*`。换武器时同时切 `grip_class` 与 `weapon_id`，且必须播 1~2 帧过渡（收械 / 出械 × 3 向），否则武器会硬跳变。

分层时的四条硬规范：

- **武器图以握把为原点**：PNG 原点落在握把上，不是图片中心，否则每把武器都要在表里补 `hand_offset`。
- **手部锚点全局统一**：所有怪的手部 `Marker2D` 用同一个局部坐标，武器才能跨怪复用。
- **背身置于身后**：`facing == UP` 时 `z_index = -1`，否则背影拿剑会盖在背上。
- **弓不随身体翻转**：武器挂在会翻转的父节点下可自动镜像，但 `bow_2h` 有自己的 `aim_dir` 与 8 档，必须单独算。

表侧（`TbEnemy` 待建）至少要有：`grip_default`（如 `melee_1h`）、`grip_alt`（可空）、`switch_hp_ratio`（如 `0.5`）。

## 朝向与瞄准（facing / aim_dir）

身体朝向是离散的，瞄准是连续的，两者必须分开——**弓不参与 4 向模型**：

| 变量 | 类型 | 用途 |
|---|---|---|
| `facing` | `int`，4 值 | 身体动画、走路、受击、近战挥击方向 |
| `aim_dir` | `Vector2` | 弓/枪的指向、箭的初速、准星位置 |

弓是挂在手部 `Marker2D` 下的独立 Sprite，按 `aim_dir` 切 **8 档**，靠镜像只需 **5 张**（与"8 向 → 5 套"同一公式）：

| 显示角度 | 用哪张 | 水平翻转 |
|---|---|---|
| 0° 右 | 0° | 否 |
| 45° 右下 | 45° | 否 |
| 90° 下 | 90° | 否 |
| 135° 左下 | 45° | 是 |
| 180° 左 | 0° | 是 |
| 225° 左上 | 315° | 是 |
| 270° 上 | 270° | 否 |
| 315° 右上 | 315° | 否 |

（5 张是 0° / 45° / 90° / 270° / 315°；上和下是自镜像，无法互相派生，所以不能只画 4 张。）

- 用**切档**而不是 `rotation`：任意角度旋转会被重采样糊掉，预画的 8 个档位像素边缘完全轴对齐。
- **视觉离散、逻辑连续**：弓的图只有 8 档，箭按 `aim_dir` 原样发射，准星精确跟鼠标，玩家感知不到量化。嫌 45° 粗就做 16 档 = 9 张。
- 箭不需要 8 档图：8×8 长条旋转或切 4 档即可，飞行时间短，看不出锯齿。
- 身体朝向：移动时朝移动方向，静止时朝 `aim_dir` 吸附。不要让它一直跟鼠标，否则跑动中身体乱转、走路动画反复重置。
- 近战伤害方向用 `facing`，远程伤害方向用 `aim_dir`，两者不混用。
- 资源落位：弓本体 `sprites/equipment/`、准星 `assets/ui/cursors/`、蓄力条 `game/ui/hud/`、蓄力光效 `game/fx/`。

## 大图（backgrounds/）

`backgrounds/` 与 `sprites/` 的导入设置**相反**，两边不要互相挪文件：

| 项 | 像素风大图 | 非像素风插画 |
|---|---|---|
| 压缩 | `VRAM Uncompressed`（块压缩会抹平像素边缘，透明边缘尤其明显） | `VRAM Compressed` 可接受 |
| Mipmap | 关（开了会糊） | 可开 |
| 过滤 | 跟随全局 Nearest | 该节点单独设 `texture_filter = Linear` |

- 单边上限 **2048**。超过必须切块：视差背景按层切横条（`Parallax2D`），大地图用 `TileMapLayer` 拼，过场长图按屏切。桌面 GPU 上限多为 16384，移动端常见 4096，2048 是两者都安全且显存可控的线。
- 切块时图块间留 1px padding，或用 `TileSet` 的 region，避免相邻块过滤渗色。
- 显存按 `宽 × 高 × 4` 字节估算：2048×2048 单张 16 MB（开 mipmap 约 21 MB），相当于 1000 张 64×64 精灵。大图数量要按这个算。
- 过滤不是导入设置：全局 `default_texture_filter=0`（Nearest）对所有权图生效，需要平滑的节点在节点上单独覆盖 `texture_filter`。
- 大图不 `preload`、不挂 autoload：用 `ResourceLoader.load_threaded_request()` 按需加载，离开场景即可释放。
- 命名：背景 `bg_{场景}.png`，视差层 `bg_parallax_{层名}.png`，过场 `cg_{章节}.png`。
- 目录挤到约 15 张再分 `title/ parallax/ cutscenes/`，不提前细分。