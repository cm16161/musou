class_name Game
extends RefCounted
## Combat simulation. Pure logic with no drawing, ported from the terminal prototype's musou/game.py.

const LOG_SIZE := 7


class Player:
	var pos: Vector2
	var hp: float = Defs.PLAYER_HP
	var aim_cell := Vector2i(1, 0)
	var aim := Vector2(1, 0)
	var meter := 0.0
	var weapon: Defs.Weapon = Defs.SWORD
	var combo_stage := 0
	var combo_timer := 0.0
	var current: Defs.AttackSpec = null
	var strike: Strike = null
	var repeats_left := 0
	var repeat_timer := 0.0
	var startup := 0.0
	var busy := 0.0
	var hurt_flash := 0.0
	var invulnerable := 0.0
	var alive := true

	func _init(p: Vector2) -> void:
		pos = p

	func set_aim(d: Vector2i) -> void:
		aim_cell = d
		aim = Vector2(d).normalized()

	func aim_name() -> String:
		return Defs.DIRECTION_NAMES[aim_cell]


class Enemy:
	var kind: Defs.EnemyType
	var pos: Vector2
	var hp: float
	var max_hp: float
	var alive := true
	var state := 'chase'      # chase | windup | stagger
	var speed: float
	var cooldown: float
	var windup := 0.0
	var stagger := 0.0
	var kb := Vector2.ZERO
	var flash := 0.0
	var corpse := 0.0
	var target: Variant = null
	var squad: Squad = null
	var slot: Variant = null  # Vector2 or null
	var post: Variant = null
	var engaged := false
	var engaged_for := 0.0
	var returning := false
	var facing := Vector2(-1, 0)
	var burn := 0.0
	var burn_tick := 0.0
	var chill := 0
	var chill_time := 0.0
	var frozen := 0.0
	var poison := 0
	var poison_time := 0.0
	var poison_tick := 0.0
	var rooted := 0.0
	var warlord := false
	var traits: Array = []
	var nemesis: Defs.Nemesis = null
	var flee_at: Array = []        # HP fractions still to cross at which this Commander considers running
	var fleeing := ''              # the side it is running for
	var walk_speed := 0.0

	func _init(p: Vector2, rng: Rng, wave := 1, k: Defs.EnemyType = null) -> void:
		kind = k if k else Defs.INFANTRY
		var level := mini(wave, Defs.WAVE_SCALE_CAP) - 1
		pos = p
		hp = roundf(kind.hp * (1 + Defs.WAVE_HP_GROWTH * level))
		max_hp = hp
		speed = rng.uniform_v(kind.speed) * (1 + Defs.WAVE_SPEED_GROWTH * level)
		cooldown = rng.uniform(0.5, 2.5)

	func tumbling() -> bool:
		return kb.length() > 3.0

	## Returns false when armour absorbed the stagger.
	func knock(direction: Vector2, distance: float, stagger_amount: float, armoured := true) -> bool:
		distance *= kind.knockback_taken
		var staggered := stagger_amount > 0 and stagger_amount >= (kind.stagger_threshold if armoured else 0.0)
		if not staggered:
			distance *= 0.5
		kb = direction * distance * Defs.KNOCKBACK_DECAY
		if staggered:
			state = 'stagger'
			stagger = maxf(stagger, stagger_amount)
		return staggered


class Room:
	var gpos: Vector2i
	var name: String
	var perk: String
	var claimed := false
	var garrison: Variant = null   # surviving defenders while the player is elsewhere; null until first entered
	var wave := 0
	var left_at := 0.0
	var defending := false         # an assault arrived while the player was here
	var captain: Enemy = null      # allied captain posted here; persists, with its HP, while the chamber is yours
	var traits: Array = []         # what the garrison's Commander and Veterans resist
	var nemesis: Defs.Nemesis = null

	func _init(p: Vector2i, n: String, k: String, c: bool) -> void:
		gpos = p
		name = n
		perk = k
		claimed = c


class Mission:
	var cols := 3
	var rows := 3
	var garrison := Defs.ENEMY_COUNT  # soldiers plus Commander in each chamber
	var time_limit := 0.0          # seconds; 0 leaves the mission untimed
	var allies := Defs.ALLY_RESERVE
	var captains := Defs.CAPTAIN_RESERVE
	var boons := false             # offer a choice of boons at the start and after every claim
	var veteran_scale := 1.0
	var warlord := false
	var layout: Variant = null     # {Vector2i: perk} for every chamber; null draws a new one each run
	var nemeses: Array = []        # Defs.Nemesis records, each given command of a chamber

	func home() -> Vector2i:
		return Vector2i(cols / 2, rows / 2)

	## Garrison size relative to the original 30, used to size waves, Veterans and assaults.
	func scale() -> float:
		return garrison / float(Defs.ENEMY_COUNT)

	func error() -> String:
		if not (1 <= cols and cols <= Defs.MAX_BOARD_SIDE and 1 <= rows and rows <= Defs.MAX_BOARD_SIDE) or cols * rows < 2:
			return 'board must be between 1x2 and %dx%d' % [Defs.MAX_BOARD_SIDE, Defs.MAX_BOARD_SIDE]
		if garrison < Defs.SQUAD_ROLES.size() + 1:
			return 'garrison needs at least %d (one per squad plus the Commander)' % (Defs.SQUAD_ROLES.size() + 1)
		if allies < 0 or captains < 0:
			return 'allies and captains cannot be negative'
		return ''

	func copy() -> Mission:
		var m := Mission.new()
		for p in ['cols', 'rows', 'garrison', 'time_limit', 'allies', 'captains', 'boons', 'veteran_scale',
				'warlord', 'layout', 'nemeses']:
			m.set(p, get(p))
		return m


class Squad:
	var role: String   # line | flank | guard | ring
	var size: int
	var side := 1

	func _init(r: String, s: int, sd := 1) -> void:
		role = r
		size = s
		side = sd


class Assault:
	var source: Room
	var target: Room
	var timer: float
	var force: Variant = null   # set once it arrives and starts besieging the target's captain

	func _init(s: Room, t: Room, w: float) -> void:
		source = s
		target = t
		timer = w

	func besieging() -> bool:
		return force != null


class Effect:
	var spec: Defs.AttackSpec
	var pos: Vector2
	var aim: Vector2
	var sweep := 1
	var t := 0.0

	func _init(s: Defs.AttackSpec, p: Vector2, a: Vector2, sw := 1) -> void:
		spec = s
		pos = p
		aim = a
		sweep = sw


## Results of one attack, gathered until all of its arrows have landed.
class Strike:
	var spec: Defs.AttackSpec
	var pending := 0
	var phase := 0
	var hits := 0
	var damage := 0
	var meter := 0.0
	var armored := false
	var killed := {}
	var backstabs := 0
	var crits := 0
	var shattered := 0
	var shocked := {}   # each foe sends out at most one arc per attack
	var resisted := false

	func _init(s: Defs.AttackSpec, p: int) -> void:
		spec = s
		pending = p


class Arc:
	var a: Vector2
	var b: Vector2
	var t := 0.0

	func _init(from: Vector2, to: Vector2) -> void:
		a = from
		b = to


class Projectile:
	var strike: Strike
	var pos: Vector2
	var dir: Vector2
	var travelled := 0.0
	var struck := {}

	func _init(s: Strike, p: Vector2, d: Vector2) -> void:
		strike = s
		pos = p
		dir = d


class Floater:
	var text: String
	var pos: Vector2
	var style: String
	var duration := 0.8
	var t := 0.0

	func _init(tx: String, p: Vector2, st: String, du := 0.8) -> void:
		text = tx
		pos = p
		style = st
		duration = du


class Stats:
	var defeated := 0
	var hits := 0
	var best_hits := 0
	var rooms_claimed := 0
	var rooms_lost := 0
	var assaults_repelled := 0
	var ally_kills := 0
	var allies_lost := 0
	var captains_lost := 0
	var veterans := 0
	var commanders := 0
	var damage_dealt := 0
	var damage_taken := 0
	var attacks := 0
	var musou_used := 0
	var backstabs := 0
	var crits := 0
	var shatters := 0
	var status_kills := 0
	var escaped := 0
	var nemeses_slain := 0
	var resisted := 0


var rng: Rng
var mission: Mission
var home: Vector2i
var width := Defs.FIELD_W
var height := Defs.FIELD_H
var player: Player
var rooms := {}            # Vector2i -> Room
var room: Room
var warlord_room: Variant = null
var warlord_reserve: Enemy = null   # the Warlord, waiting in an unvisited chamber it fell back to
var usage := {}                     # damage dealt with each weapon, by name; a run carries it between missions
var escaped: Array = []             # Nemesis records of Commanders that got away this mission
var slain: Array = []               # Nemeses killed this mission
var room_wave := 0
var enemies: Array = []
var allies: Array = []
var support_timer := Defs.ALLY_FIRST
var assaults: Array = []
var reserve: int
var captains_spare: int
var assault_timer: float
var effects: Array = []
var projectiles: Array = []
var floaters: Array = []
var messages: Array = []   # [text, style], newest last
var stats := Stats.new()
var state := 'playing'     # playing | boon | victory | gameover | timeout
var boons := {}            # slot -> status Boon
var upgrades := {}         # keys of upgrade and duo boons held
var offer: Array = []
var arcs: Array = []
var end_delay := Defs.END_SCREEN_DELAY
var time := 0.0
var hitstop := 0.0
var flash := 0.0
var flash_total := 0.0
var flash_kind := ''
var move := Vector2.ZERO
var buffered: Variant = null   # [kind, remaining]
var pending_weapon: Defs.Weapon = null
var next_enemy_attack := 0.0
var next_engage := 0.0
var _damage_log: Variant = null
var reinforce_timer := 0.0
var reinforce_points: Array = []


func _init(seed_value: Variant = null, m: Mission = null) -> void:
	rng = Rng.new(seed_value)
	mission = m if m else Mission.new()
	home = mission.home()
	player = Player.new(Vector2(width / 2.0, height * Defs.ASPECT / 2))
	rooms = _build_rooms()
	room = rooms[home]
	if mission.warlord:
		var best: Variant = null
		var best_key := []
		for pos in rooms:
			if pos == home:
				continue
			var key := [absi(pos.x - home.x) + absi(pos.y - home.y), pos.x, pos.y]
			if best == null or _tuple_less(best_key, key):
				best = pos
				best_key = key
		warlord_room = best
	if not mission.nemeses.is_empty():
		var free := rooms.keys().filter(func(pos): return pos != home and pos != warlord_room)
		var picked := rng.sample(free, mini(free.size(), mission.nemeses.size()))
		for i in picked.size():
			rooms[picked[i]].nemesis = mission.nemeses[i]
	reserve = mission.allies
	captains_spare = mission.captains
	assault_timer = Defs.ASSAULT_FIRST * assault_tempo()
	add_log('Camp secured. Claim all %d chambers!' % (rooms.size() - 1), 'info')
	if mission.time_limit:
		add_log('You have %d:%02d' % [int(mission.time_limit) / 60, int(mission.time_limit) % 60], 'hurt')
	add_log('Walk through a doorway to attack', 'dim')
	if mission.boons:
		_offer_boons()


static func _tuple_less(a: Array, b: Array) -> bool:
	for i in a.size():
		if a[i] != b[i]:
			return a[i] < b[i]
	return false


func _build_rooms() -> Dictionary:
	var chambers := []
	for gy in mission.rows:
		for gx in mission.cols:
			if Vector2i(gx, gy) != home:
				chambers.append(Vector2i(gx, gy))
	var perks := {}
	if mission.layout != null:
		perks = mission.layout.duplicate()
	else:
		# Deal the pool out in shuffled rounds: small boards get a different subset each run,
		# and big boards only repeat a perk once every perk is on the board.
		var drawn := []
		while drawn.size() < chambers.size():
			drawn += rng.sample(Defs.PERK_POOL, Defs.PERK_POOL.size())
		for i in chambers.size():
			perks[chambers[i]] = drawn[i]
	perks[home] = 'camp'
	var names := {}
	for pos in perks:
		names[pos] = Defs.room_name(pos, home, perks[pos])
	var order := names.keys()
	order.sort_custom(func(a, b): return a.y < b.y or (a.y == b.y and a.x < b.x))
	var seen := {}
	for pos in order:
		var n: int = seen.get(names[pos], 0) + 1
		seen[names[pos]] = n
		if n > 1:
			names[pos] += ' %d' % n
	var built := {}
	for pos in perks:
		built[pos] = Room.new(pos, names[pos], perks[pos], pos == home)
	return built


func time_left() -> Variant:
	return maxf(0.0, mission.time_limit - time) if mission.time_limit else null


## Multiplier on assault timings, so short missions see the same number of attacks as long ones.
func assault_tempo() -> float:
	var limit := mission.time_limit
	if not limit:
		return 1.0
	return minf(1.0, maxf(Defs.ASSAULT_TEMPO_MIN, limit / Defs.ASSAULT_TEMPO_REFERENCE))


func max_x() -> float:
	return width - 0.001


func max_y() -> float:
	return height * Defs.ASPECT - 0.001


func clamp_pos(p: Vector2) -> Vector2:
	return Vector2(clampf(p.x, 0.0, max_x()), clampf(p.y, 0.0, max_y()))


func centre() -> Vector2:
	return Vector2(width / 2.0, height * Defs.ASPECT / 2)


func alive_enemies() -> Array:
	return enemies.filter(func(e): return e.alive)


# ------------------------------------------------------------------ rooms

func chambers_total() -> int:
	return rooms.size() - 1


func held() -> int:
	var n := 0
	for r in rooms.values():
		n += 1 if r.claimed else 0
	return n - 1


func _level() -> int:
	return 1 + held() + room_wave


func doors() -> Array:
	var sides := []
	for side in Defs.DOOR_DIRS:
		if rooms.has(room.gpos + Defs.DOOR_DIRS[side]):
			sides.append(side)
	return sides


func neighbours(r: Room) -> Array:
	var found := []
	for d in Defs.DOOR_DIRS.values():
		if rooms.has(r.gpos + d):
			found.append(rooms[r.gpos + d])
	return found


func _near(r: Room, perk: String) -> bool:
	return neighbours(r).any(func(n): return n.claimed and n.perk == perk)


func _perk_held(perk: String) -> int:
	var n := 0
	for r in rooms.values():
		n += 1 if r.claimed and r.perk == perk else 0
	return n


func _side_towards(r: Room, other: Room) -> String:
	for side in Defs.DOOR_DIRS:
		if r.gpos + Defs.DOOR_DIRS[side] == other.gpos:
			return side
	return ''


func has_commander(r: Room) -> bool:
	if r == room:
		return commander() != null
	if r.claimed:
		return false
	return r.garrison == null or r.garrison.any(func(e): return e.alive and e.kind == Defs.COMMANDER)


## First and last cell along the wall that the doorway on `side` covers.
func door_cells(side: String) -> Vector2i:
	var mid: int
	var half: int
	if side == 'N' or side == 'S':
		mid = width / 2
		half = Defs.DOOR_HALF_WIDTH
	else:
		mid = height / 2
		half = Defs.DOOR_HALF_HEIGHT
	return Vector2i(mid - half, mid + half)


func neighbour(side: String) -> Room:
	return rooms.get(room.gpos + Defs.DOOR_DIRS[side])


## A point just inside the doorway on `side`.
func door_point(side: String, inset := 1.0) -> Vector2:
	var cells := door_cells(side)
	var mid := (cells.x + cells.y + 1) / 2.0
	var x := inset if side == 'W' else (max_x() - inset if side == 'E' else mid)
	var y := inset if side == 'N' else (max_y() - inset if side == 'S' else mid * Defs.ASPECT)
	return Vector2(x, y)


## Move into the room at `pos`. `via` is the wall the player walked out through.
func enter_room(pos: Vector2i, via := '') -> void:
	_leave_room()
	var r: Room = rooms[pos]
	var p := player
	if via != '':
		p.pos = door_point(Defs.OPPOSITE[via])
	room = r
	room_wave = r.wave
	effects = []
	for arrow in projectiles.duplicate():
		_end_projectile(arrow)
	floaters = []
	arcs = []
	reinforce_points = []
	buffered = null
	allies = []
	support_timer = Defs.ALLY_FIRST
	var siege: Assault = null
	for a in assaults:
		if a.target == r and a.besieging():
			siege = a
			break
	if siege:
		enemies = []
		assaults.erase(siege)
		_post_captain(r)
		_defend(r, siege.force)
	elif r.claimed:
		enemies = []
		add_log('Entered %s (yours)' % r.name, 'dim')
		if r.captain == null and r.gpos != home and captains_spare:
			_assign_captain(r)
		else:
			_post_captain(r)
	elif r.garrison == null:
		add_log('Storming %s!' % r.name, 'hurt')
		enemies = _spawn_garrison()
		flash = 0.15
		flash_kind = 'heavy'
	else:
		enemies = r.garrison
		var away := time - r.left_at
		_regroup(away)
		var rejoined := _refill(away)
		add_log('%s: %d regroup' % [r.name, enemies.size()], 'hurt')
		if rejoined:
			add_log('%d fresh soldiers rejoined' % rejoined, 'hurt')
		if enemies.any(func(e): return e.warlord):
			add_log('The WARLORD holds this chamber!', 'hurt')


func _leave_room() -> void:
	var r := room
	for e in enemies.filter(func(o): return o.alive and o.fleeing != ''):
		_escape(e)
	for a in allies:
		if a.alive and a != r.captain:
			_return_ally(a)
	if r.claimed:
		return
	var survivors := alive_enemies()
	for e in survivors:
		e.state = 'chase'
		e.target = null
		e.engaged = false
		e.returning = false
		e.kb = Vector2.ZERO
		e.flash = 0.0
	r.garrison = survivors
	r.wave = room_wave
	r.left_at = time
	if r.defending:
		r.defending = false
		stats.rooms_lost += 1
		add_log('%s is lost!' % r.name, 'hurt')
		if r.captain:
			_return_ally(r.captain)
			r.captain = null
			add_log('Its captain withdraws', 'dim')
		if allies.any(func(a): return a.alive):
			add_log('Allies fall back to the reserve', 'dim')


## Defenders recover while the player is gone, and fall back from the doorway they come in by.
func _regroup(away: float) -> void:
	var p := player
	for e in enemies:
		e.hp = minf(e.max_hp, e.hp + roundf(e.max_hp * Defs.GARRISON_REGEN * away))
		e.cooldown = maxf(e.cooldown, 1.0)
		var d: Vector2 = e.pos - p.pos
		if d.length() < Defs.ENTRY_CLEARANCE:
			var u := Defs.normalize(d)
			if u == Vector2.ZERO:
				u = Defs.normalize(centre() - p.pos)
			e.pos = clamp_pos(p.pos + u * Defs.ENTRY_CLEARANCE)


## While its Commander lives, a garrison brings back fallen soldiers during the player's absence.
func _refill(away: float) -> int:
	if not enemies.any(func(e): return e.kind == Defs.COMMANDER):
		return 0
	var count := mini(mission.garrison - enemies.size(), int(away / Defs.GARRISON_REFILL))
	var remaining := count
	while remaining > 0:
		var n := mini(Defs.REINFORCE_GROUP, remaining)
		var role := _needed_role()
		enemies += _raise_squad(_edge_point(), n, _level(), role[0], role[1])
		remaining -= n
	return count


func _claim_room() -> void:
	var r := room
	var p := player
	r.claimed = true
	r.garrison = null
	r.wave = 0
	stats.rooms_claimed += 1
	var banner: String
	if r.defending:
		r.defending = false
		stats.assaults_repelled += 1
		add_log('ASSAULT REPELLED!', 'musou')
		banner = 'ASSAULT REPELLED!'
	else:
		add_log('%s CLAIMED! (%d/%d)' % [r.name, held(), chambers_total()], 'musou')
		add_log('Perk: %s' % Defs.PERK_TEXT[r.perk], 'info')
		banner = 'CHAMBER CLAIMED!'
		if r.gpos != home and r.captain == null:
			if captains_spare:
				_assign_captain(r, true)
			else:
				add_log('No captain to spare for it', 'hurt')
	floaters.append(Floater.new(banner, p.pos + Vector2(0, -Defs.ASPECT * 2), 'musou', 2.0))
	flash = 0.4
	flash_kind = 'musou_border'
	if rooms.values().all(func(x): return x.claimed):
		state = 'victory'
		add_log('Every chamber is yours!', 'musou')
	elif mission.boons and banner == 'CHAMBER CLAIMED!':
		_offer_boons()


# ------------------------------------------------------------------ boons

func has(key: String) -> bool:
	return upgrades.has(key)


## Pause the mission for a choice of boons.
func _offer_boons() -> void:
	var drawn := Defs.draw_boons(rng, boons, upgrades)
	if not drawn.is_empty():
		offer = drawn
		state = 'boon'


## The boon that taking `boon` would replace, if any.
func replaces(boon: Variant) -> Variant:
	return boons.get(boon.slot) if boon.slot != '' else null


func choose_boon(index: int) -> void:
	if state != 'boon' or index < 0 or index >= offer.size():
		return
	var boon: Defs.Boon = offer[index]
	if boon.slot != '':
		boons[boon.slot] = boon
	else:
		upgrades[boon.key] = true
	offer = []
	state = 'playing'
	add_log('Boon: %s' % boon.name, 'musou')


## The room's soldiers plus its Commander, placed on the far side from the player.
func _spawn_garrison() -> Array:
	var p := player
	var c := centre()
	var level := _level()
	var away: float
	var spread: float
	if p.pos.distance_to(c) < 5:
		away = rng.uniform(0, TAU)
		spread = TAU
	else:
		away = (c - p.pos).angle()
		spread = PI
	var soldiers := mission.garrison - 1
	var veteran_count := roundi((Defs.INITIAL_VETERANS + held()) * mission.scale() * mission.veteran_scale)
	var indices := range(soldiers)
	var veterans := {}
	for i in rng.sample(indices, mini(soldiers, veteran_count)):
		veterans[i] = true
	var list := []
	var groups := Defs.SQUAD_ROLES.size()
	for g in groups:
		var role: String = Defs.SQUAD_ROLES[g][0]
		var side: int = Defs.SQUAD_ROLES[g][1]
		var angle: float
		if spread >= TAU:
			angle = away + (g - groups / 2) * spread / groups
		else:
			angle = away - spread / 2 + g * spread / (groups - 1)
		angle += rng.uniform(-0.2, 0.2)
		var gp := c + Vector2(cos(angle) * width * 0.38, sin(angle) * height * Defs.ASPECT * 0.38)
		var count := soldiers / groups + (1 if g < soldiers % groups else 0)
		var squad := Squad.new(role, count, side)
		for _i in count:
			var at := clamp_pos(gp + Vector2(rng.uniform(-3.5, 3.5), rng.uniform(-3.5, 3.5)))
			var kind: Defs.EnemyType = Defs.VETERAN if veterans.has(list.size()) else Defs.INFANTRY
			var e := Enemy.new(at, rng, level, kind)
			e.squad = squad
			list.append(e)
	var bp := c + Vector2(cos(away) * width * 0.25, sin(away) * height * Defs.ASPECT * 0.25)
	var boss := Enemy.new(clamp_pos(bp), rng, level, Defs.COMMANDER)
	if room.gpos == warlord_room and warlord_reserve:
		boss = warlord_reserve
		warlord_reserve = null
		boss.pos = clamp_pos(bp)
		room.traits = boss.traits
	elif room.gpos == warlord_room:
		boss.warlord = true
		boss.max_hp *= Defs.WARLORD_HP
		boss.hp = boss.max_hp
		boss.flee_at = Defs.WARLORD_RETREATS.duplicate()
		room.traits = Defs.counter_traits(usage, 1, rng)
	elif room.nemesis:
		var n := room.nemesis
		n.traits = Defs.counter_traits(usage, n.rank, rng)
		room.traits = n.traits
		boss.nemesis = n
		boss.max_hp = roundf(boss.max_hp * (1 + Defs.NEMESIS_HP * n.rank))
		boss.hp = boss.max_hp
		boss.flee_at = [Defs.FLEE_HP] if n.rank < Defs.NEMESIS_MAX_RANK else []
	else:
		boss.flee_at = [Defs.FLEE_HP]
		if Defs.TRAIT_CHANCE > 0 and rng.random() < Defs.TRAIT_CHANCE:
			room.traits = [rng.choice(Defs.TRAITS)]
	boss.traits = room.traits
	for e in list:
		if e.kind == Defs.VETERAN:
			e.traits = room.traits
	list.append(boss)
	if boss.warlord:
		add_log('The WARLORD holds this chamber!', 'hurt')
	if boss.nemesis:
		var n := boss.nemesis
		add_log('%s returns!' % n.title(), 'musou')
		add_log('Rank %d, fled from %s' % [n.rank, n.origin] if n.origin != '' else 'Rank %d nemesis' % n.rank, 'hurt')
	if room.traits.size() == 1:
		add_log('%s: %s' % [Defs.TRAIT_NAMES[room.traits[0]], Defs.TRAIT_TEXT[room.traits[0]]], 'title')
	elif not room.traits.is_empty():
		add_log('Resists ' + ', '.join(room.traits.map(func(t): return Defs.TRAIT_WEAPON[t])), 'title')
	return list


func commander() -> Enemy:
	for e in enemies:
		if e.alive and e.kind == Defs.COMMANDER:
			return e
	return null


func _edge_point() -> Vector2:
	var p := player
	var w := max_x()
	var h := max_y()
	var best_d := -1.0
	var best := Vector2.ZERO
	for _i in 20:
		var side := rng.randrange(4)
		var t := rng.random()
		var pt: Vector2 = [Vector2(t * w, 1.0), Vector2(t * w, h - 1.0), Vector2(1.0, t * h), Vector2(w - 1.0, t * h)][side]
		var d := pt.distance_to(p.pos)
		if d > best_d:
			best_d = d
			best = pt
		if d >= Defs.REINFORCE_MIN_DISTANCE:
			break
	return best


## Reinforcements keep coming for as long as the room's Commander lives.
func _update_reinforcements(dt: float) -> void:
	if room.claimed:
		return
	var alive := alive_enemies().size()
	var boss := commander()
	if reinforce_points.is_empty():
		if boss and alive <= roundi(Defs.REINFORCE_THRESHOLD * mission.scale()):
			var groups := ceili(_wave_size(alive) / float(Defs.REINFORCE_GROUP))
			for _i in groups:
				reinforce_points.append(_edge_point())
			reinforce_timer = Defs.REINFORCE_WARNING
			add_log('Wave %d: reinforcements!' % (room_wave + 2), 'hurt')
		return
	if not boss:
		reinforce_points = []
		add_log('Reinforcements fall back!', 'kill')
		return
	reinforce_timer -= dt
	if reinforce_timer > 0:
		return
	room_wave += 1
	var level := _level()
	var remaining := _wave_size(alive)
	var n := reinforce_points.size()
	for i in n:
		var count := ceili(remaining / float(n - i))
		var role := _needed_role()
		enemies += _raise_squad(reinforce_points[i], count, level, role[0], role[1])
		remaining -= count
	reinforce_points = []


func _wave_size(alive: int) -> int:
	var missing := mission.garrison - alive
	return ceili(missing / 2.0) if _near(room, 'gate') else missing


## Veterans share `traits`, by default those of the chamber the player is in.
func _raise_squad(at: Vector2, count: int, level: int, role: String, side := 1, spread := 3.0,
		traits: Variant = null) -> Array:
	var shared: Array = room.traits if traits == null else traits
	var chance := minf(Defs.VETERAN_CHANCE[2], Defs.VETERAN_CHANCE[0] + Defs.VETERAN_CHANCE[1] * (level - 1))
	var squad := Squad.new(role, count, side)
	var members := []
	for _i in count:
		var kind: Defs.EnemyType = Defs.VETERAN if rng.random() < chance else Defs.INFANTRY
		var sp := clamp_pos(at + Vector2(rng.uniform(-spread, spread), rng.uniform(-spread, spread)))
		var e := Enemy.new(sp, rng, level, kind)
		e.squad = squad
		if kind == Defs.VETERAN:
			e.traits = shared
		members.append(e)
	return members


## Reinforcements rebuild the battle line first, then the flanks, then encircle the player.
func _needed_role() -> Array:
	var squads := {}
	for e in alive_enemies():
		if e.squad:
			squads[e.squad] = true
	var lines := 0
	var flanks := []
	for sq in squads:
		if sq.role == 'line':
			lines += 1
		elif sq.role == 'flank':
			flanks.append(sq.side)
	if lines < 2:
		return ['line', 1]
	if flanks.size() < 2:
		return ['flank', -flanks[0] if flanks.size() else 1]
	return ['ring', 1]


# ------------------------------------------------------------ territory

## Claimed chambers next door send squads of allies through their doorways.
func _update_support(dt: float) -> void:
	if room.claimed:
		return
	var sides := doors().filter(func(s): return neighbour(s).claimed)
	if sides.is_empty():
		return
	support_timer -= dt
	if support_timer > 0:
		return
	support_timer = Defs.ALLY_INTERVAL
	var squad := Defs.ALLY_SQUAD + Defs.BARRACKS_SQUAD_BONUS * _perk_held('barracks')
	var present := allies.filter(func(a): return a.alive and a.kind == Defs.ALLY).size()
	var space := squad * sides.size() - present
	var arrived := 0
	for side in sides:
		var count := mini(mini(squad, space - arrived), reserve)
		if count <= 0:
			break
		reserve -= count
		var at := door_point(side, 1.5)
		for _i in count:
			var ap := clamp_pos(at + Vector2(rng.uniform(-2, 2), rng.uniform(-2, 2)))
			var ally := Enemy.new(ap, rng, 1, Defs.ALLY)
			ally.cooldown = rng.uniform(0.2, 0.8)
			allies.append(ally)
		arrived += count
	if arrived:
		add_log('Allies arrive (+%d)' % arrived, 'kill')


## Hostile chambers with a living Commander strike back at claimed chambers next door.
func _update_assault(dt: float) -> void:
	for a in assaults.duplicate():
		if a.besieging():
			var captain: Enemy = a.target.captain
			captain.hp -= Defs.CAPTAIN_SIEGE_DAMAGE * a.force.size() * dt
			if captain.hp <= 0:
				captain.alive = false
				_lose_captain(a.target)
				assaults.erase(a)
				_overrun(a.target, a.force)
			continue
		if not has_commander(a.source) or not a.target.claimed:
			add_log('%s stands down' % a.source.name, 'kill')
			assaults.erase(a)
			continue
		a.timer -= dt
		if a.timer <= 0:
			_launch_assault(a)
	if held() and assaults.size() < Defs.MAX_ASSAULTS:
		assault_timer -= dt
		if assault_timer <= 0:
			_declare_assault()


func _declare_assault() -> void:
	assault_timer = rng.uniform(Defs.ASSAULT_INTERVAL[0], Defs.ASSAULT_INTERVAL[1]) * assault_tempo()
	var targeted := {}
	var marching := {}
	for a in assaults:
		targeted[a.target] = true
		marching[a.source] = true
	var candidates := []
	for target in rooms.values():
		if not target.claimed or target.gpos == home or _near(target, 'fort') or targeted.has(target):
			continue
		for source in neighbours(target):
			if not source.claimed and source != room and not marching.has(source) and has_commander(source):
				candidates.append([source, target])
	if candidates.is_empty():
		assault_timer = Defs.ASSAULT_RETRY
		return
	var pick: Array = rng.choice(candidates)
	var warning := maxf(Defs.ASSAULT_WARNING_MIN, Defs.ASSAULT_WARNING * assault_tempo())
	warning += Defs.TOWER_WARNING_BONUS if _perk_held('tower') else 0.0
	assaults.append(Assault.new(pick[0], pick[1], warning))
	add_log('ATTACK on %s!' % pick[1].name, 'hurt')
	add_log('from %s: %.0fs' % [pick[0].name, warning], 'hurt')


## The force arrives: you fight it at once if you are there, otherwise it besieges the chamber.
func _launch_assault(a: Assault) -> void:
	var target := a.target
	var at := door_point(_side_towards(target, a.source), 3.0)
	var size := maxi(3, roundi(Defs.ASSAULT_SIZE * mission.scale()))
	var level := _level()
	var third := size / 3
	var traits := a.source.traits
	var force := (_raise_squad(at, size - 2 * third, level, 'line', 1, 5.0, traits)
			+ _raise_squad(at, third, level, 'flank', -1, 5.0, traits)
			+ _raise_squad(at, third, level, 'flank', 1, 5.0, traits))
	if target == room:
		assaults.erase(a)
		_defend(target, force)
		return
	if target.captain:
		a.force = force
		add_log('%s BESIEGED!' % target.name, 'hurt')
		add_log('Its captain holds the line', 'hurt')
	else:
		assaults.erase(a)
		_overrun(target, force)


func _force_traits(force: Array) -> Array:
	for e in force:
		if not e.traits.is_empty():
			return e.traits
	return []


func _defend(r: Room, force: Array) -> void:
	r.claimed = false
	r.traits = _force_traits(force)
	r.defending = true
	enemies += force
	support_timer = Defs.ALLY_FIRST
	add_log('%s: HOLD IT!' % r.name, 'hurt')
	flash = 0.3
	flash_kind = 'heavy'


func _assign_captain(r: Room, at_player := false) -> void:
	captains_spare -= 1
	r.captain = Enemy.new(clamp_pos(player.pos + Vector2(2, 0)), rng, 1, Defs.CAPTAIN)
	_post_captain(r, at_player)
	add_log('A captain takes command (%d spare)' % captains_spare, 'kill')


func _post_captain(r: Room, at_player := false) -> void:
	var c := r.captain
	if not (c and c.alive):
		return
	c.state = 'chase'
	c.target = null
	c.windup = 0.0
	c.flash = 0.0
	c.kb = Vector2.ZERO
	c.cooldown = maxf(c.cooldown, 0.5)
	if not at_player:
		c.pos = centre()
	if not (c in allies):
		allies.append(c)


func _lose_captain(r: Room) -> void:
	if r.captain:
		r.captain = null
		stats.captains_lost += 1
		add_log('Captain lost: %s' % r.name, 'hurt')


func _return_ally(ally: Enemy) -> void:
	if ally.kind == Defs.CAPTAIN:
		captains_spare += 1
	else:
		reserve += 1


func _overrun(target: Room, force: Array) -> void:
	target.claimed = false
	target.traits = _force_traits(force)
	target.garrison = force
	target.wave = 0
	target.left_at = time
	stats.rooms_lost += 1
	add_log('%s has fallen!' % target.name, 'hurt')


# ------------------------------------------------------------------ log

func add_log(text: String, style := 'info') -> void:
	messages.append([text, style])
	if messages.size() > LOG_SIZE:
		messages.pop_front()
	_damage_log = null


func _log_damage(amount: int) -> void:
	if _damage_log != null and time - _damage_log[0] < 1.5 and messages.size():
		var total: int = _damage_log[1] + amount
		var count: int = _damage_log[2] + 1
		messages[-1] = ['Took %d dmg (%d hits)' % [total, count], 'hurt']
		_damage_log = [time, total, count]
	else:
		messages.append(['Took %d dmg' % amount, 'hurt'])
		if messages.size() > LOG_SIZE:
			messages.pop_front()
		_damage_log = [time, amount, 1]


# --------------------------------------------------------------- input

func set_move(v: Vector2) -> void:
	move = v


func set_aim(d: Vector2i) -> void:
	player.set_aim(d)


func select_weapon(index: int) -> void:
	if state != 'playing' or index < 0 or index >= Defs.WEAPONS.size():
		return
	if Defs.WEAPONS[index] == player.weapon:
		pending_weapon = null
		return
	pending_weapon = Defs.WEAPONS[index]
	_try_switch()


func _try_switch() -> void:
	var p := player
	if not pending_weapon or p.busy > 0:
		return
	p.weapon = pending_weapon
	pending_weapon = null
	p.combo_stage = 0
	p.combo_timer = 0.0
	buffered = null
	add_log('Switched to %s' % p.weapon.name, 'info')


func request_attack(kind: String) -> void:
	if state != 'playing':
		return
	if kind == 'musou' and player.meter < 100:
		add_log('Musou not ready (%d%%)' % int(player.meter), 'dim')
		return
	buffered = [kind, Defs.ATTACK_BUFFER]
	_try_buffered()


func _try_buffered() -> void:
	var p := player
	if buffered == null or p.busy > 0:
		return
	var kind: String = buffered[0]
	buffered = null
	var weapon := p.weapon
	var s: Defs.AttackSpec
	if kind == 'light':
		var continuing := 0 < p.combo_stage and p.combo_stage < weapon.lights.size() and p.combo_timer > 0
		var stage := p.combo_stage if continuing else 0
		s = weapon.lights[stage]
		p.combo_stage = stage + 1
		p.combo_timer = s.startup + s.recovery + Defs.COMBO_WINDOW
	elif kind == 'heavy':
		s = next_finisher()
		p.combo_stage = 0
		p.combo_timer = 0.0
	else:
		if p.meter < 100:
			return
		s = weapon.musou
		p.combo_stage = 0
		p.combo_timer = 0.0
		p.meter = 0.0
		p.invulnerable = maxf(p.invulnerable, s.duration() + s.effect_time)
	_start_attack(s)


func next_finisher() -> Defs.AttackSpec:
	var p := player
	var stage := p.combo_stage if p.combo_timer > 0 else 0
	return p.weapon.finishers[mini(stage, p.weapon.finishers.size() - 1)]


func _start_attack(s: Defs.AttackSpec) -> void:
	var p := player
	p.current = s
	p.startup = s.startup
	p.busy = s.duration()
	p.strike = Strike.new(s, s.phases())
	p.repeats_left = s.phases()
	p.repeat_timer = 0.0
	if s.startup <= 0:
		_strike(s)


# --------------------------------------------------------------- combat

## One hit of the current attack (multi-hit attacks call this repeatedly).
func _strike(attack: Defs.AttackSpec) -> void:
	var p := player
	var strike := p.strike
	var s: Defs.AttackSpec = attack.finale if attack.finale and strike.phase == attack.repeat else attack
	strike.phase += 1
	p.repeats_left -= 1
	p.repeat_timer = attack.interval
	var base := p.aim
	if s.blink:
		var target := _ambush_target(s.blink)
		if target:
			var gap := target.kind.radius + 1.5
			p.pos = clamp_pos(target.pos - target.facing * gap)
			base = target.facing
	# Lines start from the player's cell centre so a horizontal thrust stays on one row.
	# A dashing line hits everything along the path from where the dash started.
	var origin := Defs.cell_center(p.pos) if s.shape == 'line' else p.pos
	if s.dash:
		p.pos = clamp_pos(p.pos + p.aim * s.dash)
		if s.shape != 'line':
			origin = p.pos
	if s.kind == 'heavy':
		flash = 0.12
		flash_kind = 'heavy'
	elif s.kind == 'musou' and strike.phase == 1:
		flash = attack.duration() - attack.startup
		flash_total = flash
		flash_kind = 'musou'
	if s.shape == 'arrow':
		_fire(strike)
		_phase_done(strike)
		return

	var aims := []
	var centres := []
	for i in s.rays:
		var a := base.rotated(deg_to_rad(360.0 * i / s.rays + s.spin * (strike.phase - 1)))
		aims.append(a)
		centres.append(origin + a * s.offset)
	for e in enemies:
		if not e.alive:
			continue
		var ec := Defs.cell_center(e.pos)
		var slack: float = e.kind.radius - Defs.INFANTRY.radius
		var found := -1
		for i in aims.size():
			if Defs.in_area(s, ec - centres[i], aims[i], slack):
				found = i
				break
		if found < 0:
			continue
		var aim: Vector2 = aims[found]
		var d: Vector2 = ec - centres[found]
		var radial := Defs.normalize(d) if d.length() > 0.1 else aim
		var direction: Vector2
		if s.shape == 'arc':
			direction = Defs.normalize(radial + aim * 0.8)
		elif s.shape == 'line':
			direction = aim
		else:
			direction = radial
		_hit(strike, e, direction, s)

	var stage := p.combo_stage if s.kind == 'light' else strike.phase
	for i in aims.size():
		effects.append(Effect.new(s, centres[i], aims[i], -1 if stage % 2 == 0 else 1))
	_phase_done(strike)


func _phase_done(strike: Strike) -> void:
	strike.pending -= 1
	if strike.pending == 0:
		_resolve(strike)


func _fire(strike: Strike) -> void:
	var p := player
	var s := strike.spec
	var at := Defs.cell_center(p.pos)
	var base := p.aim.angle() + deg_to_rad(s.spin * (strike.phase - 1))
	var angles := []
	if s.spread >= 360:
		for i in s.arrows:
			angles.append(base + TAU * i / s.arrows)
	elif s.arrows > 1:
		for i in s.arrows:
			angles.append(base + deg_to_rad(s.spread) * (2.0 * i / (s.arrows - 1) - 1))
	else:
		angles.append(base)
	strike.pending += angles.size()
	for a in angles:
		projectiles.append(Projectile.new(strike, at, Vector2.from_angle(a)))


func _ambush_target(reach: float) -> Enemy:
	var p := player
	var best: Enemy = null
	var best_d := INF
	for e in alive_enemies():
		var d: Vector2 = e.pos - p.pos
		var dist := d.length()
		if 0 < dist and dist <= reach and d.dot(p.aim) / dist >= 0.5 and dist < best_d:
			best = e
			best_d = dist
	return best


## `direction` is the way the blow travels; it lands in the back if that is the way the target faces.
static func _from_behind(e: Enemy, direction: Vector2) -> bool:
	return e.facing.dot(direction) > Defs.BACKSTAB_COS


## The status this move applies, if any, and how strong a dose.
func _slot_status(s: Defs.AttackSpec) -> Array:
	if s.kind == 'heavy':
		var fin: Variant = boons.get('finisher') if Defs.STRONG_FINISHERS.has(s) else null
		return [fin.status, Defs.FINISHER_POTENCY] if fin else ['', 0]
	var boon: Variant = boons.get(s.kind) if s.kind == 'light' or s.kind == 'musou' else null
	return [boon.status, 1] if boon else ['', 0]


func crit_chance() -> float:
	return Defs.CRIT_CHANCE + (Defs.KEEN_EYE_CHANCE if has('keen-eye') else 0.0)


func _hit(strike: Strike, e: Enemy, direction: Vector2, s: Defs.AttackSpec = null) -> void:
	if s == null:
		s = strike.spec
	var p := player
	var damage := float(s.damage)
	var backstab := false
	var blow := direction if s.shape == 'arrow' else Defs.normalize(e.pos - p.pos)
	if Defs.BACKSTABBERS.has(s) and not ('watchful' in e.traits):
		backstab = _from_behind(e, blow)
	if backstab:
		damage *= Defs.BACKSTAB_DAMAGE
		strike.backstabs += 1
		stats.backstabs += 1
	var shattered := (s.kind == 'heavy' or s.kind == 'musou') and e.chill > 0
	if shattered:
		damage += s.damage * Defs.SHATTER_BONUS * e.chill
		e.chill = 0
		e.chill_time = 0.0
		e.frozen = 0.0
		strike.shattered += 1
		stats.shatters += 1
	if e.kind == Defs.COMMANDER and _near(room, 'keep'):
		damage *= Defs.KEEP_COMMANDER_DAMAGE
	if e.rooted > 0:
		damage *= Defs.DEEP_ROOTS_BONUS if has('deep-roots') else Defs.ROOT_BONUS
	var weapon: Defs.Weapon = Defs.SPEC_WEAPON.get(s)
	var resisted := weapon != null and _resists(e, Defs.WEAKNESS[weapon.name], blow)
	if resisted:
		damage *= Defs.RESIST_DAMAGE
		strike.resisted = true
		stats.resisted += 1
	var chance := crit_chance()
	if chance > 0 and rng.random() < chance:
		damage *= Defs.CRIT_DAMAGE
		strike.crits += 1
		stats.crits += 1
	var dmg := roundi(damage)
	var dealt := mini(dmg, ceili(e.hp))
	if weapon:
		usage[weapon.name] = usage.get(weapon.name, 0) + dealt
	strike.damage += dealt
	strike.hits += 1
	stats.damage_dealt += dealt
	stats.hits += 1
	e.hp -= dmg
	var armoured := not (e.kind == Defs.VETERAN and _near(room, 'armory')) and not (backstab and e.kind != Defs.COMMANDER)
	var knockback := s.knockback * rng.uniform(0.85, 1.15)
	var stagger := s.stagger
	if resisted:
		knockback *= 0.5
		stagger = 0.0
	if not e.knock(direction, knockback, stagger, armoured) and not resisted:
		strike.armored = true
	e.flash = 0.15
	strike.meter += s.meter_per_hit
	if strike.hits == 1:
		hitstop = maxf(hitstop, s.hitstop)
	var slot := _slot_status(s)
	var status: String = slot[0]
	var potency: int = slot[1]
	if e.hp <= 0:
		e.alive = false
		e.corpse = Defs.CORPSE_TIME
		strike.killed[e.kind.name] = strike.killed.get(e.kind.name, 0) + 1
		strike.meter += e.kind.meter_on_kill
		stats.defeated += 1
		stats.veterans += 1 if e.kind == Defs.VETERAN else 0
		stats.commanders += 1 if e.kind == Defs.COMMANDER else 0
		if e.nemesis:
			_avenge(e.nemesis)
		if e.burn > 0:
			_spread_burn(e)
	elif status == 'burn':
		e.burn = maxf(e.burn, _burn_time() * potency)
	elif status == 'chill':
		for _i in potency:
			_apply_chill(e)
	elif status == 'poison':
		_apply_poison(e, potency)
	elif status == 'nature':
		e.rooted = maxf(e.rooted, (Defs.DEEP_ROOTS_TIME if has('deep-roots') else Defs.ROOT_TIME) * potency)
	if status == 'shock':
		_shock_from(e, strike, potency)
	elif shattered and has('thunderfrost'):
		_shock_from(e, strike)


## A shield only turns arrows that strike it from the front.
func _resists(e: Enemy, trait_name: String, blow: Vector2) -> bool:
	if not (trait_name in e.traits):
		return false
	return trait_name != 'shielded' or e.facing.dot(blow) < 0


# --------------------------------------------------------------- nemeses

func _avenge(n: Defs.Nemesis) -> void:
	var p := player
	slain.append(n)
	stats.nemeses_slain += 1
	p.meter = 100.0
	add_log('%s is slain!' % n.title(), 'musou')
	floaters.append(Floater.new('NEMESIS SLAIN!', p.pos + Vector2(0, -Defs.ASPECT * 3.5), 'musou', 2.0))


## Called as the Commander's HP crosses a threshold in `flee_at`; it may make for a doorway.
func _consider_flight(e: Enemy) -> void:
	while not e.flee_at.is_empty() and e.hp <= e.max_hp * e.flee_at[0]:
		e.flee_at.pop_front()
	if e.fleeing != '':
		return
	var all_doors := doors()
	var hostile := all_doors.filter(func(side): return not neighbour(side).claimed)
	var sides: Array
	if e.warlord:
		sides = hostile
	else:
		if rng.random() >= (Defs.NEMESIS_FLEE_CHANCE if e.nemesis else Defs.FLEE_CHANCE):
			return
		sides = hostile if not hostile.is_empty() else all_doors
	if sides.is_empty():
		return
	var p := player
	var best := ''
	for side in sides:
		if best == '' or door_point(side).distance_to(p.pos) > door_point(best).distance_to(p.pos):
			best = side
	e.fleeing = best
	e.state = 'chase'
	e.windup = 0.0
	e.engaged = true
	e.walk_speed = e.speed
	e.speed = Defs.FLEE_SPEED
	var who := 'The WARLORD' if e.warlord else e.nemesis.title() if e.nemesis else 'The Commander'
	add_log('%s flees %s!' % [who, Defs.SIDE_NAMES[best]], 'hurt')
	add_log('Cut it down before it escapes', 'info')
	floaters.append(Floater.new('FLEEING!', e.pos + Vector2(0, -Defs.ASPECT * 1.5), 'title', 1.5))


## The fleeing Commander reaches its doorway: the Warlord falls back next door, anyone else is gone.
func _escape(e: Enemy) -> void:
	var side := e.fleeing
	e.fleeing = ''
	var dest := neighbour(side)
	e.alive = false
	e.corpse = 0.0
	e.kb = Vector2.ZERO
	stats.escaped += 1
	enemies = enemies.filter(func(o): return o != e)
	if e.warlord:
		e.alive = true
		e.speed = e.walk_speed
		e.state = 'chase'
		e.target = null
		e.engaged = false
		e.post = null
		e.windup = 0.0
		warlord_room = dest.gpos
		if dest.garrison == null:
			warlord_reserve = e
		else:
			e.pos = centre()
			dest.garrison = dest.garrison.filter(func(o): return o.kind != Defs.COMMANDER) + [e]
			dest.traits = e.traits
		add_log('The WARLORD falls back to %s!' % dest.name, 'hurt')
		return
	var n := e.nemesis
	if n:
		n.rank = mini(Defs.NEMESIS_MAX_RANK, n.rank + 1)
	else:
		n = Defs.Nemesis.new(_nemesis_name())
	n.origin = room.name
	escaped.append(n)
	add_log('%s escapes! It will be back' % n.name, 'hurt')
	floaters.append(Floater.new('ESCAPED!', player.pos + Vector2(0, -Defs.ASPECT * 3), 'hurt', 1.8))


func _nemesis_name() -> String:
	var taken := {}
	for n in mission.nemeses + escaped:
		taken[n.name] = true
	var free := Defs.NEMESIS_NAMES.filter(func(nm): return not taken.has(nm))
	return rng.choice(free if not free.is_empty() else Defs.NEMESIS_NAMES)


# -------------------------------------------------------------- statuses

func _burn_time() -> float:
	return Defs.WILDFIRE_TIME if has('wildfire') else Defs.BURN_TIME


func _spread_burn(source: Enemy) -> void:
	var radius := Defs.WILDFIRE_SPREAD if has('wildfire') else Defs.BURN_SPREAD
	var plague := has('plague') and source.poison > 0
	for o in alive_enemies():
		if o != source and o.pos.distance_to(source.pos) <= radius:
			o.burn = maxf(o.burn, _burn_time())
			if plague:
				o.poison = maxi(o.poison, source.poison)
				o.poison_time = Defs.POISON_TIME


func _apply_poison(e: Enemy, stacks := 1) -> void:
	e.poison = mini(e.poison + stacks, Defs.VIRULENCE_MAX if has('virulence') else Defs.POISON_MAX)
	e.poison_time = Defs.POISON_TIME


func _apply_chill(e: Enemy) -> void:
	var freeze_at := Defs.DEEP_FREEZE_MAX if has('deep-freeze') else Defs.CHILL_MAX
	var cap := freeze_at - 1 if e.kind == Defs.COMMANDER else freeze_at
	e.chill = mini(e.chill + 1, cap)
	e.chill_time = Defs.CHILL_TIME
	if e.chill >= freeze_at:
		e.frozen = Defs.DEEP_FREEZE_TIME if has('deep-freeze') else Defs.FREEZE_TIME
		e.state = 'stagger'
		e.stagger = maxf(e.stagger, e.frozen)


func _shock_from(source: Enemy, strike: Strike, potency := 1) -> void:
	if strike.shocked.has(source):
		return
	strike.shocked[source] = true
	var conductor := has('conductor')
	var reach := Defs.CONDUCTOR_RANGE if conductor else Defs.SHOCK_RANGE
	var jumps := (Defs.CONDUCTOR_JUMPS if conductor else Defs.SHOCK_JUMPS) * potency
	var near := []
	var alive := alive_enemies()
	for i in alive.size():
		if alive[i] != source:
			near.append([alive[i].pos.distance_to(source.pos), i, alive[i]])
	near.sort_custom(func(a, b): return a[0] < b[0] or (a[0] == b[0] and a[1] < b[1]))
	for entry in near.slice(0, jumps):
		if entry[0] > reach:
			break
		var o: Enemy = entry[2]
		arcs.append(Arc.new(source.pos, o.pos))
		var burning := o.burn > 0
		o.knock(Defs.normalize(o.pos - source.pos), 0.0, 0.3)
		_status_damage(o, Defs.SHOCK_DAMAGE)
		if burning and has('overload'):
			o.burn = 0.0
			effects.append(Effect.new(Defs.OVERLOAD_FX, o.pos, Vector2(1, 0)))
			for n in alive_enemies():
				if n.pos.distance_to(o.pos) <= Defs.OVERLOAD_RADIUS:
					_status_damage(n, Defs.OVERLOAD_DAMAGE)


func _status_damage(e: Enemy, amount: int) -> void:
	if not e.alive:
		return
	stats.damage_dealt += mini(amount, ceili(e.hp))
	e.hp -= amount
	e.flash = maxf(e.flash, 0.1)
	if e.hp <= 0:
		var p := player
		e.alive = false
		e.corpse = Defs.CORPSE_TIME
		stats.defeated += 1
		stats.status_kills += 1
		stats.veterans += 1 if e.kind == Defs.VETERAN else 0
		stats.commanders += 1 if e.kind == Defs.COMMANDER else 0
		p.meter = minf(100.0, p.meter + e.kind.meter_on_kill)
		if e.kind == Defs.COMMANDER:
			add_log('COMMANDER DEFEATED!', 'musou')
			floaters.append(Floater.new('COMMANDER DOWN!', p.pos + Vector2(0, -Defs.ASPECT * 3), 'musou', 1.8))
		if e.nemesis:
			_avenge(e.nemesis)
		if e.burn > 0:
			_spread_burn(e)


func _tick_status(e: Enemy, dt: float) -> void:
	if e.burn > 0:
		e.burn -= dt
		e.burn_tick += dt
		while e.burn_tick >= Defs.BURN_TICK and e.alive:
			e.burn_tick -= Defs.BURN_TICK
			_status_damage(e, Defs.BURN_TICK_DAMAGE)
		if e.burn <= 0:
			e.burn = 0.0
			e.burn_tick = 0.0
	if e.chill:
		e.chill_time -= dt
		if e.chill_time <= 0:
			e.chill = 0
	e.frozen = maxf(0.0, e.frozen - dt)
	if e.poison:
		# Blight checks the root before it wears off this frame.
		var interval := Defs.POISON_TICK / 2 if has('blight') and e.rooted > 0 else Defs.POISON_TICK
		e.poison_tick += dt
		while e.poison_tick >= interval and e.alive:
			e.poison_tick -= interval
			_status_damage(e, Defs.POISON_TICK_DAMAGE * e.poison)
		e.poison_time -= dt
		if e.poison_time <= 0:
			e.poison = 0
			e.poison_time = 0.0
			e.poison_tick = 0.0
	e.rooted = maxf(0.0, e.rooted - dt)


func _resolve(strike: Strike) -> void:
	var p := player
	var s := strike.spec
	var kills := 0
	for n in strike.killed.values():
		kills += n
	var was_full := p.meter >= 100
	if s.kind != 'musou' or strike.killed.get('commander'):
		p.meter = minf(100.0, p.meter + strike.meter)
	stats.attacks += 1
	stats.best_hits = maxi(stats.best_hits, strike.hits)
	if s.kind == 'musou':
		stats.musou_used += 1

	var style := s.kind
	if strike.hits:
		add_log('%s: %d hit, %d dmg' % [s.name, strike.hits, strike.damage], style)
		var label := '%d HIT%s%s' % [strike.hits, 'S' if strike.hits > 1 else '', '!' if strike.hits >= 5 else '']
		if s.kind == 'musou':
			label = 'MUSOU x%d!' % strike.hits
		floaters.append(Floater.new(label, p.pos + Vector2(0, -Defs.ASPECT * 1.5), style))
	else:
		add_log('%s: miss' % s.name, 'dim')
	if strike.armored:
		floaters.append(Floater.new('ARMOR', p.pos + Vector2(0, Defs.ASPECT * 2.5), 'dim', 0.5))
	if strike.resisted:
		floaters.append(Floater.new('RESISTED', p.pos + Vector2(0, Defs.ASPECT * 3), 'dim', 0.7))
	if strike.backstabs:
		floaters.append(Floater.new('BACKSTAB!', p.pos + Vector2(0, -Defs.ASPECT * 2.5), 'heavy', 1.0))
	elif strike.crits:
		floaters.append(Floater.new('CRIT!', p.pos + Vector2(0, -Defs.ASPECT * 2.5), 'title', 0.8))
	if strike.shattered:
		floaters.append(Floater.new('SHATTER!', p.pos + Vector2(0, Defs.ASPECT * 2.5), 'musou', 1.0))
	if kills:
		var parts := []
		for kname in strike.killed:
			if kname == 'commander':
				continue
			var n: int = strike.killed[kname]
			parts.append('%d %s%s' % [n, kname, 's' if n > 1 and kname != 'infantry' else ''])
		if parts.size():
			add_log('Defeated ' + ', '.join(parts), 'kill')
		floaters.append(Floater.new('KO x%d' % kills, p.pos + Vector2(0, Defs.ASPECT * 1.5), 'kill', 1.0))
	if strike.killed.get('commander'):
		add_log('COMMANDER DEFEATED!', 'musou')
		add_log('No more reinforcements. Clear the room!', 'info')
		floaters.append(Floater.new('COMMANDER DOWN!', p.pos + Vector2(0, -Defs.ASPECT * 3), 'musou', 1.8))
		flash = 0.3
		flash_kind = 'heavy'
	if not was_full and p.meter >= 100:
		add_log('Musou meter FULL - press M!', 'musou')


func _hurt_player(amount: int) -> void:
	var p := player
	if p.invulnerable > 0 or state != 'playing':
		return
	amount = mini(amount, ceili(p.hp))
	p.hp -= amount
	p.hurt_flash = 0.15
	stats.damage_taken += amount
	_log_damage(amount)
	if p.hp <= 0:
		state = 'gameover'
		add_log('You have fallen...', 'hurt')


func _hurt_ally(ally: Enemy, amount: int) -> void:
	ally.hp -= amount
	ally.flash = 0.15
	if ally.hp <= 0:
		ally.alive = false
		ally.corpse = Defs.CORPSE_TIME
		if ally.kind == Defs.CAPTAIN:
			_lose_captain(room)
		else:
			stats.allies_lost += 1


func _ally_hit(ally: Enemy, e: Enemy) -> void:
	e.hp -= ally.kind.damage
	e.flash = 0.15
	var captain := ally.kind == Defs.CAPTAIN
	e.knock(Defs.normalize(e.pos - ally.pos), Defs.CAPTAIN_KNOCKBACK if captain else Defs.ALLY_KNOCKBACK,
			Defs.CAPTAIN_STAGGER if captain else Defs.ALLY_STAGGER)
	if e.hp <= 0:
		e.alive = false
		e.corpse = Defs.CORPSE_TIME
		stats.ally_kills += 1


# --------------------------------------------------------------- update

func update(dt: float) -> void:
	_update_effects(dt)
	if state == 'boon':
		return
	if state != 'playing':
		_update_knockback_only(dt)
		return
	time += dt
	if mission.time_limit and time >= mission.time_limit:
		state = 'timeout'
		add_log("Time's up!", 'hurt')
		return
	_update_player(dt)
	_update_projectiles(dt)
	if hitstop > 0:
		hitstop -= dt
	else:
		_update_enemies(dt)
		_update_allies(dt)
	_update_support(dt)
	_update_reinforcements(dt)
	_update_assault(dt)
	enemies = enemies.filter(func(e): return e.alive or e.corpse > 0 or e.kb != Vector2.ZERO)
	allies = allies.filter(func(a): return a.alive or a.corpse > 0)
	if not room.claimed and alive_enemies().is_empty() and reinforce_points.is_empty() and projectiles.is_empty():
		_claim_room()


func _update_effects(dt: float) -> void:
	if state != 'playing' and state != 'boon':
		end_delay = maxf(0.0, end_delay - dt)
	flash = maxf(0.0, flash - dt)
	for e in effects:
		e.t += dt
	effects = effects.filter(func(e): return e.t < e.spec.effect_time)
	for f in floaters:
		f.t += dt
	floaters = floaters.filter(func(f): return f.t < f.duration)
	for a in arcs:
		a.t += dt
	arcs = arcs.filter(func(a): return a.t < Defs.ARC_TIME)


func _update_player(dt: float) -> void:
	var p := player
	p.hurt_flash = maxf(0.0, p.hurt_flash - dt)
	p.invulnerable = maxf(0.0, p.invulnerable - dt)
	p.combo_timer = maxf(0.0, p.combo_timer - dt)
	if p.combo_timer <= 0:
		p.combo_stage = 0

	if p.current and p.startup > 0:
		p.startup -= dt
		if p.startup <= 0:
			_strike(p.current)
	elif p.current and p.repeats_left > 0:
		p.repeat_timer -= dt
		if p.repeat_timer <= 0:
			_strike(p.current)
	if p.busy > 0:
		p.busy -= dt
		if p.busy <= 0:
			p.current = null
	_try_switch()

	if buffered != null:
		var remaining: float = buffered[1] - dt
		buffered = [buffered[0], remaining] if remaining > 0 else null
		_try_buffered()

	var m := Defs.normalize(move)
	var factor := p.current.move_factor if p.current else 1.0
	var n := p.pos + m * Defs.PLAYER_SPEED * factor * dt
	var side := ''
	if n.x < 0:
		side = 'W'
	elif n.x > max_x():
		side = 'E'
	elif n.y < 0:
		side = 'N'
	elif n.y > max_y():
		side = 'S'
	if side != '' and side in doors():
		var cells := door_cells(side)
		var along := int(p.pos.x) if side == 'N' or side == 'S' else int(p.pos.y / Defs.ASPECT)
		if cells.x <= along and along <= cells.y:
			enter_room(neighbour(side).gpos, side)
			return
	p.pos = clamp_pos(n)


func _update_projectiles(dt: float) -> void:
	for arrow in projectiles.duplicate():
		if not (arrow in projectiles):
			continue
		var s: Defs.AttackSpec = arrow.strike.spec
		var steps := maxi(1, ceili(Defs.ARROW_SPEED * dt / Defs.ARROW_STEP))
		var step := Defs.ARROW_SPEED * dt / steps
		for _i in steps:
			arrow.pos += arrow.dir * step
			arrow.travelled += step
			if arrow.travelled > s.reach or not (0 <= arrow.pos.x and arrow.pos.x < width
					and 0 <= arrow.pos.y and arrow.pos.y < max_y() + Defs.ASPECT):
				_end_projectile(arrow)
				break
			var target := _arrow_target(arrow)
			if target:
				arrow.struck[target] = true
				_hit(arrow.strike, target, arrow.dir)
				if not s.pierce:
					_end_projectile(arrow)
					break


func _arrow_target(arrow: Projectile) -> Enemy:
	for e in enemies:
		if not e.alive or arrow.struck.has(e):
			continue
		var slack: float = e.kind.radius - Defs.INFANTRY.radius + arrow.strike.spec.width - 0.5
		var ec := Defs.cell_center(e.pos)
		if absf(arrow.pos.x - ec.x) <= 0.55 + slack and absf(arrow.pos.y - ec.y) <= Defs.ASPECT / 2 + 0.05 + slack:
			return e
	return null


func _end_projectile(arrow: Projectile) -> void:
	projectiles.erase(arrow)
	_phase_done(arrow.strike)


func _apply_knockback(e: Enemy, dt: float) -> void:
	if e.kb == Vector2.ZERO:
		return
	var n: Vector2 = e.pos + e.kb * dt
	var c := clamp_pos(n)
	if c.x != n.x:
		e.kb.x *= -0.3
	if c.y != n.y:
		e.kb.y *= -0.3
	e.pos = c
	e.kb *= exp(-Defs.KNOCKBACK_DECAY * dt)
	if e.kb.length() < 0.3:
		e.kb = Vector2.ZERO


func _update_knockback_only(dt: float) -> void:
	for e in enemies + allies:
		e.flash = maxf(0.0, e.flash - dt)
		_apply_knockback(e, dt)


## Soldiers break off to fight an ally close by; otherwise they, and always the Commander, want the player.
func _enemy_target(e: Enemy, living_allies: Array) -> Variant:
	var p := player
	if e.kind == Defs.COMMANDER or living_allies.is_empty():
		return p
	var nearest: Enemy = null
	var nd := INF
	for a in living_allies:
		var d: float = a.pos.distance_squared_to(e.pos)
		if d < nd:
			nd = d
			nearest = a
	var dist := sqrt(nd)
	if dist < Defs.SKIRMISH_RANGE and dist < p.pos.distance_to(e.pos):
		return nearest
	return p


# ----------------------------------------------------------- formations

## Gives every soldier in a squad a place to stand.
func _plan_formations(alive: Array) -> void:
	var p := player
	var boss := commander()
	var squads := {}
	for e in alive:
		e.slot = null
		if e.squad:
			if not squads.has(e.squad):
				squads[e.squad] = []
			squads[e.squad].append(e)
	for sq in squads:
		var members: Array = squads[sq]
		if (sq.role == 'line' or sq.role == 'flank') and boss and members.size() <= sq.size * Defs.ROUT_FRACTION:
			sq.role = 'guard'
			add_log('A squad breaks and falls back', 'kill')
		elif sq.role == 'guard' and not boss:
			sq.role = 'ring'

	var bearing := func(members: Array) -> Vector2:
		var c := Vector2.ZERO
		for e in members:
			c += e.pos
		return Defs.normalize(c / members.size() - p.pos)

	var main := Vector2.ZERO
	for sq in squads:
		if sq.role == 'line':
			main += bearing.call(squads[sq])
	main = Defs.normalize(main)
	if main == Vector2.ZERO:
		main = bearing.call([boss]) if boss else Vector2(1, 0)
	var ring := []
	for sq in squads:
		var members: Array = squads[sq]
		if sq.role == 'line':
			var b: Vector2 = bearing.call(members)
			if b == Vector2.ZERO:
				b = main
			var axis := Vector2(-b.y, b.x)
			var c := p.pos + b * Defs.LINE_RANGE
			members.sort_custom(func(x, y): return (x.pos - p.pos).dot(axis) < (y.pos - p.pos).dot(axis))
			for i in members.size():
				var offset := (i - (members.size() - 1) / 2.0) * Defs.FORMATION_SPACING
				members[i].slot = c + axis * offset
		elif sq.role == 'flank':
			var r := Defs.FLANK_RANGE
			var f := Vector2.ZERO
			# Swing round as far as the walls allow, or the flank piles up against the wall beside the player.
			for angle in [Defs.FLANK_ANGLE, 75.0, 50.0, 25.0]:
				f = main.rotated(deg_to_rad(angle * sq.side))
				var at := p.pos + f * r
				if 1.0 <= at.x and at.x <= max_x() - 1.0 and 1.0 <= at.y and at.y <= max_y() - 1.0:
					break
			_arc(members, p.pos, r, f.angle(), Defs.FORMATION_SPACING / r)
		elif sq.role == 'guard':
			_arc(members, boss.pos, Defs.GUARD_RANGE, 0.0, TAU / members.size())
		else:
			ring += members
	if ring.size():
		_arc(ring, p.pos, Defs.RING_RANGE, 0.0, TAU / ring.size())
	if boss and not boss.engaged:
		if boss.post == null:
			boss.post = boss.pos
		boss.slot = boss.post
	for e in alive:
		if e.slot != null:
			e.slot = clamp_pos(e.slot)


## Spreads members along an arc around `origin` centred on angle `centre_angle`, keeping their order around it.
static func _arc(members: Array, origin: Vector2, radius: float, centre_angle: float, step: float) -> void:
	var key := func(e) -> float: return fposmod((e.pos - origin).angle() - centre_angle + PI, TAU)
	members.sort_custom(func(a, b): return key.call(a) < key.call(b))
	for i in members.size():
		var a := centre_angle + (i - (members.size() - 1) / 2.0) * step
		members[i].slot = origin + Vector2.from_angle(a) * radius


## Hands out the few places in the fight: the nearest ready soldier steps up when one frees.
func _update_engagement(alive: Array, dt: float) -> void:
	var p := player
	var engaged := 0
	for e in alive:
		if e.engaged and e.squad:
			e.engaged_for += dt
			if e.engaged_for > Defs.ENGAGE_TIMEOUT and e.state != 'windup':
				e.engaged = false
				e.returning = true
			else:
				engaged += 1
	if engaged >= Defs.MAX_ENGAGED or time < next_engage:
		return
	var boss := commander()
	var guards_fight: bool = (boss == null or boss.pos.distance_to(p.pos) < Defs.GUARD_AGGRO
			or alive.all(func(e): return e.squad == null or e.squad.role == 'guard'))
	var best: Enemy = null
	var best_d := INF
	for e in alive:
		if e.squad and not e.engaged and e.state == 'chase' and e.cooldown <= 0 \
				and (guards_fight or e.squad.role != 'guard'):
			var d: float = e.pos.distance_squared_to(p.pos)
			if d < best_d:
				best = e
				best_d = d
	if best:
		best.engaged = true
		best.engaged_for = 0.0
		next_engage = time + Defs.ENGAGE_GAP


func _commander_advances(boss: Enemy, alive: Array) -> bool:
	return (boss.pos.distance_to(player.pos) < Defs.COMMANDER_AGGRO or boss.hp < boss.max_hp
			or not alive.any(func(e): return e.squad and e.squad.role != 'guard'))


func _update_enemies(dt: float) -> void:
	var p := player
	var alive := alive_enemies()
	var living_allies := allies.filter(func(a): return a.alive)
	var bodies := alive + living_allies
	_plan_formations(alive)
	_update_engagement(alive, dt)
	var attackers := 0
	for e in alive:
		if e.state == 'windup' and e.target == p and e.kind.uses_attack_slot:
			attackers += 1
	for e in enemies:
		e.flash = maxf(0.0, e.flash - dt)
		_apply_knockback(e, dt)
		if not e.alive:
			e.corpse = maxf(0.0, e.corpse - dt)
			continue
		_tick_status(e, dt)
		if not e.alive:
			continue
		if not e.flee_at.is_empty() and e.hp <= e.max_hp * e.flee_at[0]:
			_consider_flight(e)

		var kind: Defs.EnemyType = e.kind
		var slow: float = 1.0 - Defs.CHILL_SLOW * e.chill
		e.cooldown -= dt * slow
		if e.state != 'windup' or e.target == null:
			e.target = _enemy_target(e, living_allies)
		var target: Variant = e.target
		var d: Vector2 = target.pos - e.pos
		var dist := d.length()
		if dist == 0.0:
			dist = 1e-6
		var u := d / dist
		var v := Vector2.ZERO
		var seek := 0.0
		if e.state != 'stagger':
			e.facing = Defs.turn_towards(e.facing, u, Defs.ENEMY_TURN_RATE * dt)

		if e.state == 'stagger':
			e.stagger -= dt
			if e.stagger <= 0 and not e.tumbling():
				e.state = 'chase'
				e.cooldown = maxf(e.cooldown, 0.4)
		elif e.state == 'windup':
			e.windup -= dt * slow
			if e.windup <= 0:
				if dist <= kind.hit_range:
					if target == p:
						_hurt_player(kind.damage)
					elif target.alive:
						_hurt_ally(target, kind.damage)
				if kind == Defs.COMMANDER:
					effects.append(Effect.new(Defs.COMMANDER_SLAM, e.pos, Vector2(1, 0)))
					flash = 0.1
					flash_kind = 'heavy'
				e.state = 'chase'
				e.cooldown = rng.uniform_v(kind.cooldown)
				if target == p and kind.uses_attack_slot:
					attackers -= 1
				if target == p and e.squad:
					e.engaged = false
					e.returning = true
		elif e.fleeing != '':
			var exit_v: Vector2 = door_point(e.fleeing, 0.5) - e.pos
			if exit_v.length() <= Defs.FLEE_EXIT:
				_escape(e)
				continue
			v = exit_v.normalized() * e.speed
		else:
			if kind == Defs.COMMANDER and not e.engaged and _commander_advances(e, alive):
				e.engaged = true
				add_log('The Commander advances!', 'hurt')
			var loose: bool = e.squad == null and kind != Defs.COMMANDER
			var fighting: bool = loose or e.engaged or target != p
			if fighting and dist > kind.reach * 0.8:
				seek = 1.0
			elif not fighting and e.slot != null:
				var s: Vector2 = e.slot - e.pos
				var sd := s.length()
				if sd < 1.0:
					e.returning = false
				if sd > 0.4:
					var pace: float = e.speed * minf(1.0, sd / 1.5)
					if not e.returning and e.slot.distance_to(p.pos) > e.pos.distance_to(p.pos) + 0.5:
						pace *= Defs.RETREAT_FACTOR
					v += s / sd * pace
			# Soldiers holding formation still strike a player who walks into reach.
			if dist <= kind.reach and e.cooldown <= 0 and (fighting or target == p):
				if target != p or not kind.uses_attack_slot:
					e.state = 'windup'
					e.windup = kind.windup
				elif attackers < Defs.MAX_ATTACKERS and time >= next_enemy_attack:
					e.state = 'windup'
					e.windup = kind.windup
					attackers += 1
					next_enemy_attack = time + Defs.ENEMY_ATTACK_GAP

		v += u * e.speed * seek

		var sep := Vector2.ZERO
		for o in bodies:
			if o == e:
				continue
			var od_v: Vector2 = e.pos - o.pos
			var od := od_v.length()
			var radius: float = (kind.radius + o.kind.radius) * Defs.SEPARATION_FACTOR
			if od >= radius:
				continue
			if od < 1e-3:
				od_v = Vector2.from_angle(rng.uniform(0, TAU))
				od = 1.0
			sep += od_v / od * ((radius - od) / radius)
		var space := Defs.PLAYER_PERSONAL_SPACE + kind.radius - Defs.INFANTRY.radius
		var pd: Vector2 = e.pos - p.pos
		var pdist := pd.length()
		if 1e-6 < pdist and pdist < space:
			sep += pd / pdist * ((space - pdist) / space) * 2
		v += sep * Defs.SEPARATION_STRENGTH

		if e.state == 'windup':
			v *= 0.3
		var limit: float = e.speed * 1.6
		if v.length() > limit:
			v = v.normalized() * limit
		if e.rooted > 0:
			v = Vector2.ZERO
		e.pos = clamp_pos(e.pos + v * dt * slow)
	_resolve_overlaps(bodies)


## Allies go after the nearest soldier and leave the Commander to the player.
func _update_allies(dt: float) -> void:
	var targets := enemies.filter(func(e): return e.alive and e.kind != Defs.COMMANDER)
	for a in allies:
		a.flash = maxf(0.0, a.flash - dt)
		_apply_knockback(a, dt)
		if not a.alive:
			a.corpse = maxf(0.0, a.corpse - dt)
			continue
		a.cooldown -= dt
		if a.state == 'windup':
			a.windup -= dt
			if a.windup <= 0:
				var t: Enemy = a.target
				if t.alive and t.pos.distance_to(a.pos) <= a.kind.hit_range:
					_ally_hit(a, t)
				a.state = 'chase'
				a.cooldown = rng.uniform_v(a.kind.cooldown)
			continue
		if targets.is_empty():
			continue
		var t: Enemy = a.target
		if not (t and t.alive and t.pos.distance_to(a.pos) < Defs.ALLY_FOCUS_RANGE):
			var nd := INF
			for e in targets:
				var d: float = e.pos.distance_squared_to(a.pos)
				if d < nd:
					nd = d
					t = e
			a.target = t
		var dist: float = t.pos.distance_to(a.pos)
		if dist > a.kind.reach * 0.8:
			a.pos = clamp_pos(a.pos + (t.pos - a.pos) / dist * a.speed * dt)
			a.facing = Defs.normalize(t.pos - a.pos)
		if dist <= a.kind.reach and a.cooldown <= 0:
			a.state = 'windup'
			a.windup = a.kind.windup
			a.target = t


func _resolve_overlaps(bodies: Array) -> void:
	for i in bodies.size():
		var a: Enemy = bodies[i]
		for j in range(i + 1, bodies.size()):
			var b: Enemy = bodies[j]
			var d := b.pos - a.pos
			var dist := d.length()
			var spacing := a.kind.radius + b.kind.radius
			if dist >= spacing:
				continue
			if dist < 1e-3:
				d = Vector2.from_angle(rng.uniform(0, TAU))
				dist = 1.0
			# Lighter bodies get shoved out of the way of heavier ones.
			var wa := a.kind.knockback_taken
			var wb := b.kind.knockback_taken
			var overlap := spacing - dist
			a.pos = clamp_pos(a.pos - d / dist * overlap * wa / (wa + wb))
			b.pos = clamp_pos(b.pos + d / dist * overlap * wb / (wa + wb))
