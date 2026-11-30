extends Node
## 配置表访问入口，在「项目设置 → 自动加载」注册为 Cfg。
##
## 数据来源：
##   res://configs/gen/schema.gd —— Luban 生成的表结构（全局类 Schema）
##   res://configs/json/*.json   —— Luban 生成的数据，由 _load_json 读取
## 重新生成配置只需执行 configs/gen.bat，然后重启游戏（或调用 reload()）。

const DATA_DIR := "res://configs/json/"

## 全部表，结构见 res://configs/gen/schema.gd（如 tables.tbItem、tables.tbGlobalConfig）
var tables: Schema.CfgTables


func _ready() -> void:
	reload()


## 重新读取全部配置，可用于运行期热更
func reload() -> void:
	tables = Schema.CfgTables.new(_load_json)


## 按 id 取道具，未找到返回 null
func get_item(id: int) -> Schema.DemoItem:
	return tables.tbItem.get_item(id)


# Luban 生成的 Schema.CfgTables.new(loader) 需要一个 Callable：
# 入参是数据文件名（不含 .json），返回 JSON.parse_string 后的 Variant
func _load_json(file_name: String) -> Variant:
	var path := DATA_DIR + file_name + ".json"
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		push_error("配置加载失败：%s（导出时需在「非资源文件过滤」中加入 *.json）" % path)
		return null
	var text := file.get_as_text()
	file.close()
	var parsed: Variant = JSON.parse_string(text)
	if parsed == null:
		push_error("配置解析失败，请检查 JSON 语法：%s" % path)
	return parsed