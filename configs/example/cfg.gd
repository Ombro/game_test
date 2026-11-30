# Godot 4 + GDScript 读取 Luban 配置的最小示例
#
# 说明：工程内已有正式实现 res://game/core/cfg.gd（自动加载为 Cfg），
# 本文件仅保留为最小参考，不需要挂载。
#
# 使用步骤：
#   1. 在 configs 目录执行 gen.bat，得到 gen/schema.gd 与 json/*.json
#   2. configs 已位于本 Godot 工程内（res://configs），无需再拷贝：
#      res://configs/gen/schema.gd（提供全局类 Schema）、res://configs/json/*.json
#   3. 加载脚本放到 res://game/core 下，并在「项目设置 → 自动加载」里注册为 Cfg
#   4. 任意脚本里 Cfg.tables.tbItem.get_item(1001) 即可访问配置

extends Node

const DATA_DIR := "res://configs/json/"

var tables: Schema.CfgTables


func _ready() -> void:
	tables = Schema.CfgTables.new(_load_json)
	_demo()


# Luban 生成的 Schema.CfgTables.new(loader) 需要一个 Callable：
# 入参是数据文件名（不含 .json），返回 JSON.parse_string 后的 Variant
func _load_json(file_name: String) -> Variant:
	var path := DATA_DIR + file_name + ".json"
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		push_error("配置加载失败：%s（导出时记得把 *.json 加入「非资源文件过滤」）" % path)
		return null
	var text := file.get_as_text()
	file.close()
	return JSON.parse_string(text)


func _demo() -> void:
	# map 表：按索引取单条 + 遍历全部
	var item := tables.tbItem.get_item(1001)
	print("道具：%s 品质：%s 价格：%d" % [item.name, Schema.DemoQuality.keys()[item.quality], item.price])

	for it in tables.tbItem.get_data_list():
		print("  %d %s tags=%s" % [it.id, it.name, it.tags])
		for reward in it.rewards:
			print("    奖励 %d x%d" % [reward.item_id, reward.count])

	# mode="one" 表：直接点字段访问
	print("服务器：%s 等级上限：%d" % [tables.tbGlobalConfig.server_name, tables.tbGlobalConfig.max_level])