class_name Rng
extends RefCounted
## The handful of Python `random` calls the simulation uses, over Godot's generator.

var _r := RandomNumberGenerator.new()


func _init(seed_value: Variant = null) -> void:
	if seed_value == null:
		_r.randomize()
	else:
		_r.seed = int(seed_value)


func random() -> float:
	return _r.randf()


func uniform(a: float, b: float) -> float:
	return _r.randf_range(a, b)


func uniform_v(range_v: Vector2) -> float:
	return _r.randf_range(range_v.x, range_v.y)


func randrange(n: int) -> int:
	return _r.randi_range(0, n - 1)


func randint(a: int, b: int) -> int:
	return _r.randi_range(a, b)


func choice(items: Array) -> Variant:
	return items[randrange(items.size())]


func sample(items: Array, k: int) -> Array:
	var pool := items.duplicate()
	for i in k:
		var j := randint(i, pool.size() - 1)
		var t: Variant = pool[i]
		pool[i] = pool[j]
		pool[j] = t
	return pool.slice(0, k)
