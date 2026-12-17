extends Node2D
## Plays a run of missions, or one mission with --single. Owns input and draws everything with
## CanvasItem calls: the simulation (Game, Run) has no nodes of its own.
##
## Options go after `--` on the command line, as in the terminal prototype:
##   godot --path godot -- --single --board 3x2 --garrison 15 --time 5

const UNIT := 12.0                       # pixels per visual unit
const FIELD_ORIGIN := Vector2(28, 64)
const WALL := 20.0
const HUD_X := 920.0
const HUD_W := 348.0
const LINE := 19.0
const AIM_RELEASE_GRACE := 0.1           # letting go of a diagonal's two keys a moment apart keeps the diagonal

const STYLE := {
	'info': Color(0.9, 0.9, 0.92),
	'dim': Color(0.55, 0.55, 0.62),
	'hurt': Color(1.0, 0.38, 0.36),
	'kill': Color(0.42, 0.95, 0.5),
	'musou': Color(0.35, 0.95, 1.0),
	'light': Color(1.0, 0.9, 0.35),
	'heavy': Color(1.0, 0.42, 0.3),
	'enemy': Color(1.0, 0.25, 0.25),
	'title': Color(1.0, 0.8, 0.25),
	'commander': Color(0.85, 0.45, 1.0),
	'player': Color(0.45, 0.8, 1.0),
}
const EFFECT_COLOURS := {
	'light': Color(1.0, 0.9, 0.35),
	'heavy': Color(1.0, 0.35, 0.2),
	'musou': Color(0.35, 0.95, 1.0),
	'enemy': Color(1.0, 0.15, 0.15),
}
const SPRITES := ['player', 'infantry', 'veteran', 'commander', 'warlord', 'ally', 'captain', 'corpse', 'arrow',
		'axe', 'knife', 'floor', 'wall', 'icon_sword', 'icon_spear', 'icon_axe', 'icon_bow', 'icon_daggers',
		'icon_magic', 'node_battle', 'node_elite', 'node_rest', 'node_boss']
const UNIT_SPRITES := ['player', 'infantry', 'veteran', 'commander', 'warlord', 'ally', 'captain']

var tex := {}
var font: Font
var run: Run = null
var game: Game = null
var single: Game.Mission = null
var seed_value: Variant = null
var board_override: Variant = null
var garrison_override: Variant = null
var frame := 0
var shake := Vector2.ZERO
var aim_diagonal_at := -10.0
var click_zones: Array = []   # [Rect2, index] for the choices on screen, rebuilt every draw


func _ready() -> void:
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	font = ThemeDB.fallback_font
	for n in SPRITES:
		tex[n] = load('res://assets/sprites/%s.png' % n)
	for n in UNIT_SPRITES:
		tex[n + '_flash'] = load('res://assets/sprites/%s_flash.png' % n)
	var err := _parse_args(OS.get_cmdline_user_args())
	if err != '':
		push_error(err)
		print(err)
		get_tree().quit(2)
		return
	_new_session()


func _parse_args(args: PackedStringArray) -> String:
	var m := Game.Mission.new()
	m.boons = true
	var is_single := false
	var board: Variant = null
	var garrison: Variant = null
	var i := 0
	while i < args.size():
		var a := args[i]
		var value := args[i + 1] if i + 1 < args.size() else ''
		match a:
			'--single':
				is_single = true
				i -= 1
			'--no-boons':
				m.boons = false
				i -= 1
			'--board':
				var parts := value.to_lower().split('x')
				if parts.size() != 2 or not parts[0].is_valid_int() or not parts[1].is_valid_int():
					return '--board: use COLSxROWS, e.g. 3x2'
				board = Vector2i(int(parts[0]), int(parts[1]))
				m.cols = board.x
				m.rows = board.y
			'--garrison':
				garrison = int(value)
				m.garrison = garrison
			'--time':
				m.time_limit = float(value) * 60
			'--allies':
				m.allies = int(value)
			'--captains':
				m.captains = int(value)
			'--seed':
				seed_value = int(value)
			_:
				return 'unknown option %s' % a
		i += 2
	var problem := m.error()
	if problem != '':
		return problem
	if is_single:
		single = m
	else:
		board_override = board
		garrison_override = garrison
	return ''


func _new_session() -> void:
	if single:
		run = null
		game = Game.new(seed_value, single)
	else:
		run = Run.new(seed_value, board_override, garrison_override)
		game = null


# ------------------------------------------------------------------ input

func _unhandled_input(event: InputEvent) -> void:
	var click := event as InputEventMouseButton
	if click and click.pressed and click.button_index == MOUSE_BUTTON_LEFT:
		var at := get_global_mouse_position()
		for zone in click_zones:
			if zone[0].has_point(at):
				_choose(zone[1])
				return
		return
	var press := event as InputEventKey
	if not press or not press.pressed or press.echo:
		return
	var key := press.keycode
	if key == KEY_ESCAPE:
		get_tree().quit()
		return
	var number := -1
	if key >= KEY_1 and key <= KEY_9:
		number = key - KEY_1
	if game == null:
		if number >= 0:
			_choose(number)
		elif key == KEY_R and run.state() in ['won', 'lost']:
			_new_session()
		return
	if game.state == 'boon':
		if number >= 0:
			game.choose_boon(number)
		return
	if key == KEY_R and game.state != 'playing' and game.end_delay <= 0:
		if run:
			run.finish(game)
			game = null
		else:
			_new_session()
	elif number >= 0:
		game.select_weapon(number)
	elif key == KEY_SPACE:
		game.request_attack('light')
	elif key == KEY_H:
		game.request_attack('heavy')
	elif key == KEY_M:
		game.request_attack('musou')


## A number key or a click on a choice: a node on the map, a reward, or a boon mid-mission.
func _choose(index: int) -> void:
	if game:
		if game.state == 'boon':
			game.choose_boon(index)
		return
	if run.state() == 'map':
		run.choose(index)
		if run.state() == 'mission':
			game = run.start()
	elif run.state() == 'reward':
		run.pick(index)


func _held(keys: Array) -> bool:
	return keys.any(func(k): return Input.is_physical_key_pressed(k))


func _physics_process(delta: float) -> void:
	if game == null:
		return
	var move := Vector2(
			int(_held([KEY_D])) - int(_held([KEY_A])),
			int(_held([KEY_S])) - int(_held([KEY_W])))
	game.set_move(move)
	var aim := Vector2i(
			int(_held([KEY_RIGHT])) - int(_held([KEY_LEFT])),
			int(_held([KEY_DOWN])) - int(_held([KEY_UP])))
	var now := Time.get_ticks_msec() / 1000.0
	if aim != Vector2i.ZERO:
		var current := game.player.aim_cell
		if aim.x != 0 and aim.y != 0:
			aim_diagonal_at = now
			game.set_aim(aim)
		elif not (current.x != 0 and current.y != 0 and now - aim_diagonal_at < AIM_RELEASE_GRACE
				and (aim.x == current.x or aim.y == current.y)):
			game.set_aim(aim)
	game.update(delta)


func _process(_delta: float) -> void:
	frame += 1
	shake = Vector2(randf_range(-3, 3), randf_range(-3, 3)) if game and game.hitstop > 0 else Vector2.ZERO
	queue_redraw()


# ------------------------------------------------------------------ drawing helpers

func to_screen(p: Vector2) -> Vector2:
	return FIELD_ORIGIN + shake + p * UNIT


func field_size() -> Vector2:
	return Vector2(Defs.FIELD_W, Defs.FIELD_H * Defs.ASPECT) * UNIT


func blink() -> bool:
	return frame % 30 < 15


## Centred and right-aligned text with no width is placed around `at` instead of within a box.
func text(at: Vector2, s: String, colour := Color(0.9, 0.9, 0.92), size := 14, align := HORIZONTAL_ALIGNMENT_LEFT,
		width := -1.0) -> void:
	if width <= 0 and align != HORIZONTAL_ALIGNMENT_LEFT:
		var w := font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
		at.x -= w / 2 if align == HORIZONTAL_ALIGNMENT_CENTER else w
		align = HORIZONTAL_ALIGNMENT_LEFT
		width = -1.0
	draw_string_outline(font, at, s, align, width, size, 4, Color(0, 0, 0, 0.8 * colour.a))
	draw_string(font, at, s, align, width, size, colour)


func bar(rect: Rect2, value: float, maximum: float, colour: Color) -> void:
	draw_rect(rect, Color(0.1, 0.1, 0.12))
	var fill := rect
	fill.size.x *= clampf(value / maximum, 0.0, 1.0) if maximum > 0 else 0.0
	draw_rect(fill, colour)
	draw_rect(rect, Color(0, 0, 0), false, 1.0)


func panel(rect: Rect2, border: Color) -> void:
	draw_rect(rect, Color(0.06, 0.06, 0.09, 0.94))
	draw_rect(rect, border, false, 2.0)


func sprite(key: String, centre: Vector2, size: float, flip := false, tint := Color.WHITE, angle := 0.0) -> void:
	var t: Texture2D = tex[key]
	var dims := Vector2(t.get_width(), t.get_height()) * (size / t.get_height())
	draw_set_transform(centre, angle, Vector2(-1 if flip else 1, 1))
	draw_texture_rect(t, Rect2(-dims / 2, dims), false, tint)
	draw_set_transform(Vector2.ZERO, 0, Vector2.ONE)


func hp_colour(hp: float) -> Color:
	return Color(0.35, 0.9, 0.4) if hp > 50 else (Color(1, 0.8, 0.25) if hp > 25 else Color(1, 0.3, 0.3))


func boon_line(boons: Dictionary, upgrades: Dictionary) -> String:
	var parts := []
	for slot in Defs.SLOTS:
		var b: Variant = boons.get(slot)
		parts.append('%s:%s' % [slot[0].to_upper(), Defs.STATUS_SHORT[b.status] if b else '---'])
	return ' '.join(parts) + (' +%d' % upgrades.size() if upgrades.size() else '')


# ------------------------------------------------------------------ frame

func _draw() -> void:
	click_zones = []
	draw_rect(Rect2(Vector2.ZERO, Vector2(1280, 720)), Color(0.07, 0.07, 0.1))
	if game:
		_draw_field()
		_draw_hud()
		if game.state == 'boon':
			_draw_offer('CHOOSE A BOON', game.offer, game.replaces)
		elif game.state != 'playing':
			_draw_mission_end()
	else:
		_draw_run_map()
		_draw_run_panel()
		if run.state() == 'reward':
			_draw_offer(run.reward_title.to_upper(), run.offer, run.replaces)
		elif run.state() in ['won', 'lost']:
			_draw_run_end()


# ------------------------------------------------------------------ field

func _draw_field() -> void:
	var g := game
	var size := field_size()
	var origin := FIELD_ORIGIN + shake
	draw_texture_rect(tex.wall, Rect2(origin - Vector2(WALL, WALL), size + Vector2(WALL, WALL) * 2), true)
	draw_texture_rect(tex.floor, Rect2(origin, size), true)
	_draw_doors()
	_draw_header()

	for e in g.enemies:
		if e.alive and e.kind == Defs.COMMANDER and e.state == 'windup':
			_draw_slam_telegraph(e)
	var p := g.player
	if p.current and p.startup > 0:
		_draw_area(p.current, p.pos, p.aim, Color(1, 0.3, 0.2, 0.25 + 0.15 * sin(frame * 0.5)), false)
	if g.reinforce_points.size() and blink():
		for at in g.reinforce_points:
			var c := to_screen(at)
			draw_circle(c, 13, Color(0.8, 0.1, 0.1, 0.8))
			text(c + Vector2(0, 7), '!', Color.WHITE, 22, HORIZONTAL_ALIGNMENT_CENTER, 0)
	for fx in g.effects:
		_draw_effect(fx)

	var bodies: Array = []
	for e in g.enemies + g.allies:
		if not e.alive:
			_draw_corpse(e)
		else:
			bodies.append(e)
	bodies.append(p)
	bodies.sort_custom(func(a, b): return a.pos.y < b.pos.y)
	for b in bodies:
		if b == p:
			_draw_player()
		else:
			_draw_unit(b)
	for arrow in g.projectiles:
		_draw_projectile(arrow)
	for a in g.arcs:
		_draw_lightning(to_screen(a.a), to_screen(a.b))
	for f in g.floaters:
		var k: float = f.t / f.duration
		var at: Vector2 = to_screen(f.pos) - Vector2(0, k * 26)
		var colour: Color = STYLE.get(f.style, STYLE.info)
		colour.a = 1.0 if k < 0.7 else (1.0 - k) / 0.3
		text(at, f.text, colour, 22 if f.duration >= 1.8 else 16, HORIZONTAL_ALIGNMENT_CENTER, 0)
	_draw_screen_flash()


func _draw_doors() -> void:
	var g := game
	var size := field_size()
	var origin := FIELD_ORIGIN + shake
	for side in g.doors():
		var cells := g.door_cells(side)
		var r: Game.Room = g.neighbour(side)
		var colour := Color(0.3, 0.85, 0.4) if r.claimed else Color(0.9, 0.25, 0.25)
		var rect: Rect2
		if side == 'N' or side == 'S':
			var x0 := cells.x * UNIT
			var w := (cells.y + 1 - cells.x) * UNIT
			rect = Rect2(origin + Vector2(x0, -WALL if side == 'N' else size.y), Vector2(w, WALL))
		else:
			var y0 := cells.x * Defs.ASPECT * UNIT
			var h := (cells.y + 1 - cells.x) * Defs.ASPECT * UNIT
			rect = Rect2(origin + Vector2(-WALL if side == 'W' else size.x, y0), Vector2(WALL, h))
		draw_texture_rect(tex.floor, rect, true)
		draw_rect(rect, Color(colour, 0.35))
		draw_rect(rect, colour, false, 2.0)
		var mid := rect.get_center()
		var out := Vector2(Defs.DOOR_DIRS[side]) * 6
		draw_colored_polygon(PackedVector2Array([mid + out, mid - out + out.orthogonal(), mid - out - out.orthogonal()]),
				colour)


func _draw_header() -> void:
	var g := game
	var r := g.room
	var title := r.name
	var colour: Color = STYLE.kill
	if r.defending:
		title += '  -  DEFEND IT!'
		colour = STYLE.hurt
	elif not r.claimed:
		title += '  -  wave %d' % (g.room_wave + 1)
		colour = STYLE.hurt
	else:
		title += '  (yours)'
	text(Vector2(FIELD_ORIGIN.x - WALL, 28), title, colour, 20)
	text(Vector2(FIELD_ORIGIN.x - WALL, 48), 'Perk: ' + Defs.PERK_TEXT[r.perk], STYLE.kill if r.claimed else STYLE.dim, 13)
	var right := FIELD_ORIGIN.x + field_size().x + WALL
	var left_t: Variant = g.time_left()
	if left_t == null:
		text(Vector2(right, 28), '%d:%02d' % [int(g.time) / 60, int(g.time) % 60], STYLE.dim, 20,
				HORIZONTAL_ALIGNMENT_RIGHT, 0)
	else:
		var secs := ceili(left_t)
		var c: Color = STYLE.info
		if left_t <= 30:
			c = STYLE.hurt if blink() else Color.WHITE
		elif left_t <= 60:
			c = STYLE.title
		text(Vector2(right - 200, 28), '%d:%02d' % [secs / 60, secs % 60], c, 22, HORIZONTAL_ALIGNMENT_RIGHT, 200)


func _draw_slam_telegraph(boss: Game.Enemy) -> void:
	var c := to_screen(boss.pos)
	var r := Defs.COMMANDER_SLAM.reach * UNIT
	var k := 1.0 - clampf(boss.windup / boss.kind.windup, 0.0, 1.0)
	draw_circle(c, r, Color(1, 0.1, 0.1, 0.12))
	draw_circle(c, r * k, Color(1, 0.15, 0.1, 0.25))
	draw_arc(c, r, 0, TAU, 48, Color(1, 0.2, 0.2, 0.6 + 0.4 * sin(frame * 0.6)), 2.0, true)


## The area `s` covers from `origin` aiming along `aim`; `filled` false draws the outline only.
func _draw_area(s: Defs.AttackSpec, origin: Vector2, aim: Vector2, colour: Color, filled := true) -> void:
	for i in s.rays:
		var a := aim.rotated(deg_to_rad(360.0 * i / s.rays))
		var centre := to_screen(origin + a * s.offset)
		var pts := _area_points(s, centre, a, 1.0)
		if filled:
			draw_colored_polygon(pts, colour)
		else:
			pts.append(pts[0])
			draw_polyline(pts, colour, 2.0, true)


func _area_points(s: Defs.AttackSpec, centre: Vector2, aim: Vector2, reveal: float, sweep := 1) -> PackedVector2Array:
	var pts := PackedVector2Array()
	var reach := s.reach * UNIT
	if s.shape == 'line' or s.shape == 'arrow':
		var across := aim.orthogonal() * maxf(s.width, 0.5) * UNIT
		var along := aim * reach * reveal
		return PackedVector2Array([centre + across, centre + along + across, centre + along - across, centre - across])
	if s.shape == 'circle' or s.half_angle >= 180:
		for i in 32:
			pts.append(centre + Vector2.from_angle(TAU * i / 32.0) * reach * (0.55 + 0.45 * reveal))
		return pts
	var half := deg_to_rad(s.half_angle)
	var start := aim.angle() - half * sweep
	var span := 2 * half * reveal * sweep
	pts.append(centre)
	for i in 17:
		pts.append(centre + Vector2.from_angle(start + span * i / 16.0) * reach)
	return pts


func _draw_effect(fx: Game.Effect) -> void:
	var s := fx.spec
	var k := fx.t / s.effect_time
	var reveal := clampf(fx.t / (s.effect_time * 0.4), 0.05, 1.0)
	var colour: Color = EFFECT_COLOURS.get(s.kind, EFFECT_COLOURS.light)
	if s == Defs.FROST_NOVA or s == Defs.BLIZZARD:
		colour = Color(0.6, 0.9, 1.0)
	elif s == Defs.CHAIN_LIGHTNING:
		colour = Color(1, 1, 0.5)
	elif s in [Defs.FIREBALL, Defs.METEOR, Defs.CATACLYSM, Defs.CATACLYSM_END]:
		colour = Color(1, 0.55, 0.15)
	var centre := to_screen(fx.pos)
	var pts := _area_points(s, centre, fx.aim, reveal, fx.sweep)
	draw_colored_polygon(pts, Color(colour, 0.35 * (1.0 - k)))
	var edge := pts.duplicate()
	if s.shape == 'arc' and s.half_angle < 180:
		edge.remove_at(0)
	else:
		edge.append(edge[0])
	draw_polyline(edge, Color(colour, 1.0 - k), 3.0, true)
	if s == Defs.CHAIN_LIGHTNING:
		_draw_lightning(centre, centre + fx.aim * s.reach * UNIT)


func _draw_lightning(a: Vector2, b: Vector2) -> void:
	var pts := PackedVector2Array([a])
	var normal := (b - a).orthogonal().normalized()
	for i in range(1, 6):
		pts.append(a.lerp(b, i / 6.0) + normal * randf_range(-6, 6))
	pts.append(b)
	draw_polyline(pts, Color(1, 1, 0.6), 2.0, true)
	draw_polyline(pts, Color(1, 1, 1, 0.5), 4.0, true)


func _unit_sprite(e: Game.Enemy) -> String:
	if e.kind == Defs.COMMANDER:
		return 'warlord' if e.warlord else 'commander'
	return e.kind.name


func _unit_size(e: Game.Enemy) -> float:
	if e.kind == Defs.COMMANDER:
		return 60.0 if e.warlord else 52.0
	return 32.0


func _draw_corpse(e: Game.Enemy) -> void:
	var k := clampf(e.corpse / Defs.CORPSE_TIME, 0.0, 1.0)
	var tint := Color(0.4, 1, 0.5, k) if e.kind == Defs.ALLY or e.kind == Defs.CAPTAIN else Color(1, 1, 1, k)
	sprite('corpse', to_screen(e.pos), _unit_size(e) * 0.9, e.facing.x < 0, tint)


func _draw_unit(e: Game.Enemy) -> void:
	var c := to_screen(e.pos)
	var size := _unit_size(e)
	var look := _unit_sprite(e)
	var friendly: bool = e.kind == Defs.ALLY or e.kind == Defs.CAPTAIN
	draw_set_transform(c + Vector2(0, size * 0.42), 0, Vector2(1, 0.35))
	draw_circle(Vector2.ZERO, size * 0.38, Color(0, 0, 0, 0.35))
	if e.engaged and not friendly and e.kind != Defs.COMMANDER:
		draw_arc(Vector2.ZERO, size * 0.5, 0, TAU, 24, Color(1, 0.2, 0.2, 0.9), 3.0)
	if e.kind == Defs.CAPTAIN:
		draw_arc(Vector2.ZERO, size * 0.5, 0, TAU, 24, Color(1, 0.85, 0.3, 0.9), 3.0)
	draw_set_transform(Vector2.ZERO, 0, Vector2.ONE)
	if e.rooted > 0:
		for i in 5:
			var base := c + Vector2(-size * 0.35 + i * size * 0.17, size * 0.42)
			draw_line(base, base + Vector2(sin(i * 2.1) * 4, -size * 0.35), Color(0.45, 0.3, 0.12), 3.0)

	var tint := Color.WHITE
	var angle := 0.0
	if e.frozen > 0:
		tint = Color(0.55, 0.85, 1.0)
	elif e.chill > 0:
		tint = Color(0.75, 0.92, 1.0)
	elif e.burn > 0 and frame % 8 < 4:
		tint = Color(1.0, 0.65, 0.35)
	elif e.poison > 0 and frame % 10 < 5:
		tint = Color(0.6, 1.0, 0.5)
	if e.state == 'windup' and not friendly and e.kind != Defs.COMMANDER:
		tint = tint * Color(1.0, 1.0, 0.45)
	if e.fleeing != '' and frame % 12 < 6:
		tint = Color(1.0, 0.9, 0.3)
	if e.tumbling():
		angle = frame * 0.6
	elif e.state == 'stagger' and e.frozen <= 0:
		angle = 0.25 * sin(frame * 0.5)
	var lunge := Vector2.ZERO
	if e.state == 'windup' and e.target:
		var k := 1.0 - clampf(e.windup / e.kind.windup, 0.0, 1.0)
		lunge = Defs.normalize(e.target.pos - e.pos) * (-3.0 + 9.0 * k * k)
	var flip: bool = e.facing.x < 0
	sprite(look, c + lunge, size, flip, tint, angle)
	if e.flash > 0:
		sprite(look + '_flash', c + lunge, size, flip, Color(1, 1, 1, 0.85), angle)
	if e.frozen > 0:
		draw_rect(Rect2(c - Vector2(size, size) * 0.45, Vector2(size, size) * 0.9), Color(0.7, 0.95, 1, 0.3))
		draw_rect(Rect2(c - Vector2(size, size) * 0.45, Vector2(size, size) * 0.9), Color(0.85, 1, 1, 0.8), false, 2)
	if e.burn > 0:
		for i in 3:
			var flick := c + Vector2((i - 1) * 7, -size * 0.45 - fmod(frame * 0.7 + i * 5, 10))
			draw_circle(flick, 3, Color(1, 0.5 + 0.2 * i, 0.1, 0.85))
	if e.poison > 0:
		draw_circle(c + Vector2(size * 0.35, -size * 0.3 - fmod(frame * 0.4, 8)), 2.5, Color(0.5, 1, 0.3, 0.85))
	if e.state == 'windup' and not friendly and e.kind != Defs.COMMANDER:
		text(c + Vector2(0, -size * 0.55), '!', Color(1, 0.9, 0.2), 18, HORIZONTAL_ALIGNMENT_CENTER, 0)
	if e.kind != Defs.INFANTRY and e.kind != Defs.ALLY and e.hp < e.max_hp:
		var w := size * 0.9
		var colour := Color(0.85, 0.45, 1.0) if e.kind == Defs.COMMANDER else (Color(0.4, 0.95, 0.5) if friendly
				else Color(1, 0.35, 0.3))
		bar(Rect2(c + Vector2(-w / 2, -size * 0.62), Vector2(w, 4)), e.hp, e.max_hp, colour)


func _draw_player() -> void:
	var p := game.player
	var c := to_screen(p.pos)
	draw_set_transform(c + Vector2(0, 14), 0, Vector2(1, 0.35))
	draw_circle(Vector2.ZERO, 12, Color(0, 0, 0, 0.35))
	draw_arc(Vector2.ZERO, 16, 0, TAU, 24, Color(0.4, 0.8, 1, 0.9), 2.0)
	draw_set_transform(Vector2.ZERO, 0, Vector2.ONE)
	if p.invulnerable > 0:
		draw_circle(c, 22, Color(0.35, 0.95, 1, 0.18 + 0.1 * sin(frame * 0.4)))
	var tint := Color(1, 0.4, 0.4) if p.hurt_flash > 0 else Color.WHITE
	sprite('player', c, 32, p.aim.x < 0, tint)
	if p.hurt_flash > 0:
		sprite('player_flash', c, 32, p.aim.x < 0, Color(1, 0.3, 0.3, 0.6))
	var icon: String = p.weapon.icon
	sprite(icon, c + p.aim * 22, 22, false, Color.WHITE, p.aim.angle() + PI / 4)
	var tip := c + p.aim * 38
	draw_colored_polygon(PackedVector2Array([tip + p.aim * 6, tip + p.aim.orthogonal() * 5, tip - p.aim.orthogonal() * 5]),
			Color(0.45, 0.85, 1, 0.9))


func _draw_projectile(arrow: Game.Projectile) -> void:
	var s: Defs.AttackSpec = arrow.strike.spec
	var c := to_screen(arrow.pos)
	if s == Defs.FIREBOLT:
		draw_circle(c, 7, Color(1, 0.45, 0.1, 0.5))
		draw_circle(c, 4, Color(1, 0.85, 0.3))
	elif s == Defs.AXE_THROW:
		sprite('axe', c, 24, false, Color.WHITE, frame * 0.5)
	elif s == Defs.FAN_OF_KNIVES:
		sprite('knife', c, 12, false, Color.WHITE, arrow.dir.angle())
	else:
		var size := 9.0 if s == Defs.POWER_SHOT else 6.0
		var tint := Color(0.5, 1, 1) if s.kind == 'musou' else Color.WHITE
		sprite('arrow', c, size, false, tint, arrow.dir.angle())


func _draw_screen_flash() -> void:
	var g := game
	if g.flash <= 0:
		return
	var rect := Rect2(FIELD_ORIGIN - Vector2(WALL, WALL), field_size() + Vector2(WALL, WALL) * 2)
	if g.flash_kind == 'heavy':
		draw_rect(rect, Color(1, 0.2, 0.1, minf(0.25, g.flash)))
	elif g.flash_kind == 'musou':
		draw_rect(rect, Color(0.3, 0.9, 1, 0.08))
		draw_rect(rect, Color(0.3, 0.95, 1, 0.8 if blink() else 0.4), false, 6.0)
	elif g.flash_kind == 'musou_border':
		draw_rect(rect, Color(0.3, 0.95, 1, minf(1.0, g.flash * 3)), false, 8.0)


# ------------------------------------------------------------------ HUD

func _draw_hud() -> void:
	var g := game
	var p := g.player
	var x := HUD_X
	var y := 24.0
	panel(Rect2(x - 10, 6, HUD_W + 6, 708), Color(0.25, 0.25, 0.3))
	text(Vector2(x, y), 'MUSOU', STYLE.title, 20)
	y += LINE + 6

	text(Vector2(x, y), 'HP', STYLE.info, 14)
	bar(Rect2(x + 56, y - 12, 220, 14), p.hp, Defs.PLAYER_HP, hp_colour(p.hp))
	text(Vector2(x + 284, y), '%d' % ceili(p.hp), hp_colour(p.hp), 14)
	y += LINE
	text(Vector2(x, y), 'MUSOU', STYLE.musou, 14)
	var ready := p.meter >= 100
	bar(Rect2(x + 56, y - 12, 220, 14), p.meter, 100, Color(0.35, 0.95, 1) if not ready or blink() else Color.WHITE)
	text(Vector2(x + 284, y), 'READY' if ready else '%d%%' % int(p.meter), STYLE.musou, 14)
	y += LINE + 4

	for i in Defs.WEAPONS.size():
		var w: Defs.Weapon = Defs.WEAPONS[i]
		var box := Rect2(x + i * 56, y - 14, 50, 40)
		var current := w == p.weapon
		var pending := w == g.pending_weapon
		draw_rect(box, Color(0.2, 0.35, 0.5) if current else Color(0.12, 0.12, 0.16))
		draw_rect(box, STYLE.player if current else (STYLE.light if pending else Color(0.3, 0.3, 0.35)), false, 2.0)
		sprite(w.icon, box.get_center() + Vector2(6, -2), 28)
		text(box.position + Vector2(4, 14), str(i + 1), STYLE.info if current else STYLE.dim, 13)
	y += 42
	var action := 'Ready'
	var action_colour: Color = STYLE.dim
	if p.current:
		action = '%s (%s)' % [p.current.name, 'charging' if p.startup > 0 else 'recovery']
		action_colour = EFFECT_COLOURS.get(p.current.kind, STYLE.info)
	var shown: Defs.Weapon = g.pending_weapon if g.pending_weapon else p.weapon
	text(Vector2(x, y), shown.name, STYLE.light if g.pending_weapon else STYLE.player, 14)
	text(Vector2(x + 80, y), action, action_colour, 14)
	y += LINE

	text(Vector2(x, y), 'Combo', STYLE.info, 14)
	var chain := p.weapon.lights.size()
	for stage in range(1, chain + 1):
		var r := Rect2(x + 56 + (stage - 1) * 30, y - 12, 24, 14)
		draw_rect(r, STYLE.light if p.combo_stage >= stage else Color(0.2, 0.2, 0.25))
	if p.combo_stage and p.combo_timer > 0:
		draw_rect(Rect2(x + 150, y - 7, minf(130, p.combo_timer * 90), 4), STYLE.light)
	y += LINE
	var finisher := g.next_finisher()
	var stage_n: int = p.weapon.finishers.find(finisher) + 1
	text(Vector2(x, y), 'H >', STYLE.dim, 14)
	text(Vector2(x + 56, y), 'C%d %s' % [stage_n, finisher.name], STYLE.heavy if stage_n > 1 else STYLE.dim, 14)
	y += LINE + 4

	var r := g.room
	var alive := g.alive_enemies().size()
	var friends := g.allies.filter(func(a): return a.alive).size()
	text(Vector2(x, y), 'Foes %d   Allies %d' % [alive, friends], STYLE.info, 14)
	if g.reinforce_points.size():
		text(Vector2(x + 180, y), 'reinf %.1fs' % g.reinforce_timer, STYLE.hurt, 14)
	y += LINE
	var boss := g.commander()
	if boss:
		text(Vector2(x, y), 'WARLORD' if boss.warlord else 'CMDR', STYLE.commander, 14)
		bar(Rect2(x + 76, y - 12, 200, 14), boss.hp, boss.max_hp, STYLE.commander)
		text(Vector2(x + 284, y), '%d' % ceili(boss.hp), STYLE.commander, 14)
	elif r.captain and r.captain.alive:
		text(Vector2(x, y), 'CAPT', STYLE.kill, 14)
		bar(Rect2(x + 76, y - 12, 200, 14), r.captain.hp, r.captain.max_hp, STYLE.kill)
		text(Vector2(x + 284, y), '%d' % maxi(0, int(r.captain.hp)), STYLE.kill, 14)
	elif not r.claimed:
		text(Vector2(x, y), 'No Commander - clear the room!', STYLE.kill, 14)
	y += LINE
	var resists := '/'.join(r.traits.map(func(t): return Defs.TRAIT_WEAPON[t]))
	if boss and boss.fleeing != '':
		text(Vector2(x, y), 'FLEEING - cut it down!', STYLE.title, 14)
	elif boss and boss.nemesis:
		text(Vector2(x, y), '%s R%d resists %s' % [boss.nemesis.title(), boss.nemesis.rank, resists], STYLE.musou, 14,
				HORIZONTAL_ALIGNMENT_LEFT, HUD_W)
	elif not r.traits.is_empty() and not r.claimed:
		text(Vector2(x, y), '%s: resists %s' % [Defs.TRAIT_NAMES[r.traits[0]], resists], STYLE.title, 14)
	y += LINE
	text(Vector2(x, y), 'Army  %d allies  %d captains spare' % [g.reserve, g.captains_spare],
			STYLE.kill if g.reserve else STYLE.hurt, 14)
	y += LINE
	text(Vector2(x, y), 'Boon  ' + boon_line(g.boons, g.upgrades), STYLE.musou if g.boons.size() else STYLE.dim, 14)
	y += LINE + 6

	y = _draw_minimap(x, y)
	y += 6

	text(Vector2(x, y), 'Combat log', STYLE.dim, 13)
	y += LINE
	for entry in g.messages:
		text(Vector2(x, y), entry[0], STYLE.get(entry[1], STYLE.info), 13, HORIZONTAL_ALIGNMENT_LEFT, HUD_W)
		y += LINE - 2
	text(Vector2(x, 690), 'WASD move  arrows aim  1-6 weapon', STYLE.dim, 12)
	text(Vector2(x, 706), 'SPACE light  H heavy  M musou  ESC quit', STYLE.dim, 12)


func _threat(a: Game.Assault) -> String:
	if not a.besieging():
		return 'ATTACK %.0fs' % a.timer
	var c: Game.Enemy = a.target.captain
	return 'CAPT %d%%' % maxi(0, int(100 * c.hp / c.max_hp))


## Sieges under way first, then the attack that arrives soonest.
func _threat_first(a: Game.Assault, b: Game.Assault) -> bool:
	if a.besieging() != b.besieging():
		return a.besieging()
	return a.timer < b.timer


func _draw_minimap(x: float, y: float) -> float:
	var g := game
	var m := g.mission
	var cell := 26.0
	var targets := {}
	for a in g.assaults:
		targets[a.target] = true
	for gy in m.rows:
		for gx in m.cols:
			var r: Game.Room = g.rooms[Vector2i(gx, gy)]
			var box := Rect2(x + gx * (cell + 4), y + gy * (cell + 4), cell, cell)
			var colour := Color(0.75, 0.2, 0.2)
			if r.claimed:
				colour = Color(0.25, 0.7, 0.35)
			draw_rect(box, colour)
			if Vector2i(gx, gy) == g.home:
				text(box.get_center() + Vector2(0, 5), '+', Color.WHITE, 16, HORIZONTAL_ALIGNMENT_CENTER, 0)
			if r == g.room:
				draw_rect(box.grow(2), STYLE.player, false, 3.0)
				draw_circle(box.get_center(), 5, Color.WHITE)
			if targets.has(r) and blink():
				draw_rect(box, Color(1, 0.9, 0.2, 0.6))
				text(box.get_center() + Vector2(0, 6), '!', Color(0.6, 0, 0), 18, HORIZONTAL_ALIGNMENT_CENTER, 0)
	var lx := x + m.cols * (cell + 4) + 10
	var status := 'Held %d/%d' % [g.held(), g.chambers_total()]
	var status_colour: Color = STYLE.kill
	if g.assaults.size():
		var sorted := g.assaults.duplicate()
		sorted.sort_custom(_threat_first)
		status = ' | '.join(sorted.map(_threat))
		status_colour = STYLE.hurt
	text(Vector2(lx, y + 12), status, status_colour, 14)
	text(Vector2(lx, y + 30), 'green yours  red hostile', STYLE.dim, 12)
	text(Vector2(lx, y + 46), '+ camp   ! under attack', STYLE.dim, 12)
	return y + maxf(m.rows * (cell + 4), 56.0) + 4


# ------------------------------------------------------------------ overlays

func _draw_offer(title: String, options: Array, replaces: Callable) -> void:
	var card_w := 260.0
	var gap := 16.0
	var total := options.size() * card_w + (options.size() - 1) * gap
	var left := 450 - total / 2
	var top := 200.0
	draw_rect(Rect2(Vector2.ZERO, Vector2(900, 720)), Color(0, 0, 0, 0.55))
	text(Vector2(450, top - 30), title, STYLE.title, 26, HORIZONTAL_ALIGNMENT_CENTER, 0)
	for i in options.size():
		var o: Variant = options[i]
		var rect := Rect2(left + i * (card_w + gap), top, card_w, 250)
		var hover := rect.has_point(get_global_mouse_position())
		panel(rect, STYLE.musou if hover else Color(0.3, 0.5, 0.6))
		text(rect.position + Vector2(16, 34), str(i + 1), STYLE.title, 26)
		text(rect.position + Vector2(50, 34), o.name, STYLE.musou, 18)
		var status: String = o.status if 'status' in o else ''
		if status != '':
			draw_circle(rect.position + Vector2(card_w - 24, 26), 9, _status_colour(status))
		draw_multiline_string(font, rect.position + Vector2(16, 70), o.text, HORIZONTAL_ALIGNMENT_LEFT, card_w - 32,
				15, -1, STYLE.info)
		var replaced: Variant = replaces.call(o)
		if replaced:
			text(rect.position + Vector2(16, 232), 'replaces ' + replaced.name, STYLE.hurt, 14)
		click_zones.append([rect, i])
	text(Vector2(450, top + 290), 'Press 1-%d or click' % options.size(), STYLE.dim, 16, HORIZONTAL_ALIGNMENT_CENTER, 0)


func _status_colour(status: String) -> Color:
	return {'burn': Color(1, 0.5, 0.15), 'chill': Color(0.6, 0.9, 1), 'shock': Color(1, 1, 0.4),
			'poison': Color(0.5, 1, 0.3), 'nature': Color(0.55, 0.4, 0.2)}.get(status, Color.WHITE)


func _draw_mission_end() -> void:
	var g := game
	var s := g.stats
	var won := g.state == 'victory'
	var title: String = {'victory': 'ALL CHAMBERS CLAIMED', 'timeout': "TIME'S UP"}.get(g.state, 'DEFEATED')
	var limit := g.mission.time_limit
	var limit_text := ' / %d:%02d' % [int(limit) / 60, int(limit) % 60] if limit else ''
	var rows := [
		['Board', '%dx%d' % [g.mission.cols, g.mission.rows]],
		['Time', '%d:%02d%s' % [int(g.time) / 60, int(g.time) % 60, limit_text]],
		['Chambers held', '%d/%d' % [g.held(), g.chambers_total()]],
		['Chambers lost', s.rooms_lost],
		['Assaults held', s.assaults_repelled],
		['Enemies defeated', s.defeated],
		['  by allies', s.ally_kills],
		['  veterans', s.veterans],
		['  commanders', s.commanders],
		['Allies lost', s.allies_lost],
		['Captains lost', s.captains_lost],
		['Attacks used', s.attacks],
		['Best attack', '%d hits' % s.best_hits],
		['Damage dealt', s.damage_dealt],
		['Damage taken', s.damage_taken],
		['Musou attacks', s.musou_used],
		['Backstabs / crits', '%d / %d' % [s.backstabs, s.crits]],
		['Shatters', s.shatters],
		['Status kills', s.status_kills],
		['Fled / avenged', '%d / %d' % [s.escaped, s.nemeses_slain]],
	]
	var rect := Rect2(250, 90, 400, 90 + rows.size() * 22)
	panel(rect, STYLE.kill if won else STYLE.hurt)
	text(Vector2(450, rect.position.y + 36), title, STYLE.kill if won else STYLE.hurt, 24,
			HORIZONTAL_ALIGNMENT_CENTER, 0)
	var y := rect.position.y + 66
	for row in rows:
		text(Vector2(rect.position.x + 30, y), row[0], STYLE.info, 15)
		text(Vector2(rect.end.x - 30, y), str(row[1]), STYLE.info, 15, HORIZONTAL_ALIGNMENT_RIGHT, 0)
		y += 22
	if g.end_delay <= 0:
		var footer := 'R restart    ESC quit'
		if run:
			footer = 'R continue    ESC quit' if won else 'R end the run    ESC quit'
		text(Vector2(450, rect.end.y - 6), footer, STYLE.dim, 15, HORIZONTAL_ALIGNMENT_CENTER, 0)


# ------------------------------------------------------------------ run map

func _node_position(n: Run.MapNode, floor_size: int) -> Vector2:
	return Vector2(450 + (n.index - (floor_size - 1) / 2.0) * 170, 650 - n.floor_index * 110)


func _draw_run_map() -> void:
	var floor_shown := mini(run.floor_number() + (1 if run.state() == 'map' else 0), Run.FLOORS)
	text(Vector2(40, 40), 'THE FORTRESS ROAD', STYLE.title, 26)
	text(Vector2(40, 64), 'floor %d/%d' % [floor_shown, Run.FLOORS], STYLE.dim, 16)
	var positions := {}
	for nodes in run.floors:
		for n in nodes:
			positions[n] = _node_position(n, nodes.size())
	var taken := {}
	for n in run.path:
		taken[n] = true
	for n in positions:
		for child in n.children:
			var on_path := taken.has(n) and taken.has(child)
			draw_line(positions[n], positions[child], STYLE.kill if on_path else Color(0.3, 0.3, 0.36),
					4.0 if on_path else 2.0, true)
	var choices: Array = run.choices() if run.state() == 'map' else []
	var here: Variant = run.path[-1] if run.path.size() else null
	for n in positions:
		var at: Vector2 = positions[n]
		var ring := Color(0.3, 0.3, 0.36)
		var fill := Color(0.12, 0.12, 0.16)
		if n == here:
			ring = STYLE.player
			fill = Color(0.2, 0.35, 0.5)
		elif taken.has(n):
			ring = STYLE.kill
		elif n in choices:
			ring = STYLE.musou if blink() else STYLE.title
			fill = Color(0.18, 0.22, 0.28)
		elif n.kind == Run.BOSS:
			ring = STYLE.hurt
		draw_circle(at, 30, fill)
		draw_arc(at, 30, 0, TAU, 32, ring, 3.0, true)
		sprite(Run.KIND_ICONS[n.kind], at, 36, false, Color.WHITE if n in choices or taken.has(n) or n == here
				or n.kind == Run.BOSS else Color(0.6, 0.6, 0.65))
		if n in choices:
			var i := choices.find(n)
			text(at + Vector2(-46, -18), str(i + 1), STYLE.title, 22)
			click_zones.append([Rect2(at - Vector2(32, 32), Vector2(64, 64)), i])


func _draw_run_panel() -> void:
	var x := HUD_X
	var y := 30.0
	panel(Rect2(x - 10, 6, HUD_W + 6, 708), Color(0.25, 0.25, 0.3))
	text(Vector2(x, y), 'RUN', STYLE.title, 20)
	y += LINE + 8
	text(Vector2(x, y), 'HP', STYLE.info, 14)
	bar(Rect2(x + 56, y - 12, 220, 14), run.hp, Defs.PLAYER_HP, hp_colour(run.hp))
	text(Vector2(x + 284, y), '%d' % ceili(run.hp), hp_colour(run.hp), 14)
	y += LINE
	text(Vector2(x, y), 'Boon  ' + boon_line(run.boons, run.upgrades), STYLE.musou if run.boons.size() else STYLE.dim,
			14)
	y += LINE
	text(Vector2(x, y), 'Army  %d allies  %d captains' % [run.allies, run.captains],
			STYLE.kill if run.allies else STYLE.hurt, 14)
	y += LINE * 2
	if run.state() == 'map':
		text(Vector2(x, y), 'Choose your next fight', STYLE.dim, 14)
		y += LINE + 4
		var choices := run.choices()
		for i in choices.size():
			var n: Run.MapNode = choices[i]
			var info := run.summary(n)
			sprite(Run.KIND_ICONS[n.kind], Vector2(x + 14, y + 14), 26)
			text(Vector2(x + 36, y + 8), '%d  %s' % [i + 1, n.name()], STYLE.title, 16)
			text(Vector2(x + 36, y + 28), info[0], STYLE.info, 13)
			text(Vector2(x + 36, y + 46), info[1], STYLE.kill, 13)
			y += 66
	if not run.nemeses.is_empty():
		y += 6
		text(Vector2(x, y), 'Nemeses at large', STYLE.dim, 13)
		y += LINE
		var ranked := run.nemeses.duplicate()
		ranked.sort_custom(func(a, b): return a.rank > b.rank)
		for n in ranked.slice(0, 3):
			text(Vector2(x, y), '%s  R%d  fled %s' % [n.name, n.rank, n.origin], STYLE.hurt, 13,
					HORIZONTAL_ALIGNMENT_LEFT, HUD_W)
			y += LINE - 2
		if ranked.size() > 3:
			text(Vector2(x, y), '+%d more' % (ranked.size() - 3), STYLE.dim, 13)
			y += LINE - 2
	y = maxf(y + 10, 560)
	text(Vector2(x, y), 'Legend', STYLE.dim, 13)
	y += 8
	var legend := [['node_battle', 'Battle'], ['node_elite', 'Elite'], ['node_rest', 'Rest'], ['node_boss', 'Boss']]
	for i in legend.size():
		sprite(legend[i][0], Vector2(x + 14 + (i % 2) * 150, y + 18 + (i / 2) * 32), 24)
		text(Vector2(x + 34 + (i % 2) * 150, y + 24 + (i / 2) * 32), legend[i][1], STYLE.dim, 14)
	text(Vector2(x, 706), '1-4 or click to choose    ESC quit', STYLE.dim, 12)


func _draw_run_end() -> void:
	var s := run.stats
	var won := run.state() == 'won'
	var lines := []
	if not won and run.lost_to:
		lines.append(['Fell in a %s on floor %d' % [run.lost_to.name().to_lower(), run.lost_to.floor_index + 1],
				STYLE.hurt])
	lines += [
		['Floor reached   %d/%d' % [run.floor_number(), Run.FLOORS], STYLE.info],
		['Missions        %d' % s.missions, STYLE.info],
		['Battle time     %d:%02d' % [int(s.time) / 60, int(s.time) % 60], STYLE.info],
		['Enemies beaten  %d' % s.defeated, STYLE.info],
		['Damage taken    %d' % s.damage_taken, STYLE.info],
		['Boons           %d' % (run.boons.size() + run.upgrades.size()), STYLE.info],
	]
	var rect := Rect2(230, 200, 440, 130 + lines.size() * 24)
	draw_rect(Rect2(Vector2.ZERO, Vector2(900, 720)), Color(0, 0, 0, 0.55))
	panel(rect, STYLE.kill if won else STYLE.hurt)
	text(Vector2(450, rect.position.y + 40), 'THE WARLORD FALLS: RUN WON' if won else 'RUN OVER',
			STYLE.kill if won else STYLE.hurt, 24, HORIZONTAL_ALIGNMENT_CENTER, 0)
	var y := rect.position.y + 78
	for l in lines:
		text(Vector2(rect.position.x + 40, y), l[0], l[1], 16)
		y += 24
	text(Vector2(450, rect.end.y - 18), 'R new run    ESC quit', STYLE.dim, 15, HORIZONTAL_ALIGNMENT_CENTER, 0)
