extends Node
## 最小验证场景：启动时打印 Cfg 里已加载的配置，确认配置链路可用。
## 后续接入正式场景后可以直接删掉。

func _ready() -> void:
	var item := Cfg.get_item(1001)
	if item == null:
		push_error("道具 1001 不存在，请检查 configs/json/demo_tbitem.json")
		return
	print("道具：%s 品质：%s 价格：%d" % [item.name, Schema.DemoQuality.keys()[item.quality], item.price])

	for it in Cfg.tables.tbItem.get_data_list():
		print("  %d %s tags=%s" % [it.id, it.name, it.tags])

	var global_cfg := Cfg.tables.tbGlobalConfig
	print("服务器：%s 等级上限：%d 初始道具 %d 个" % [global_cfg.server_name, global_cfg.max_level, global_cfg.start_items.size()])