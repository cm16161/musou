class_name Run
extends RefCounted
## A run: a branching road of missions from the first battle to the boss. Ported from musou/run.py.

const BATTLE := 'battle'
const ELITE := 'elite'
const REST := 'rest'
const BOSS := 'boss'
const KIND_NAMES := {BATTLE: 'Battle', ELITE: 'Elite', REST: 'Rest', BOSS: 'Boss'}
const KIND_ICONS := {BATTLE: 'node_battle', ELITE: 'node_elite', REST: 'node_rest', BOSS: 'node_boss'}

const FLOORS := 6
# Node kinds each floor draws from (weighted by repetition). The floor before the boss is all rest,
# so every path gets one, and floor 3 always offers at least one.
const FLOOR_KINDS := [
	[BATTLE],
	[BATTLE, BATTLE, ELITE],
	[BATTLE, ELITE, REST],
	[BATTLE, BATTLE, ELITE],
	[REST],
	[BOSS],
]
const FLOOR_WIDTH := Vector2i(2, 4)
const BRANCH_CHANCE := 0.5

const BATTLE_BOARDS := [Vector2i(2, 2), Vector2i(3, 2), Vector2i(2, 3), Vector2i(4, 1), Vector2i(5, 1)]
const ELITE_BOARDS := [Vector2i(3, 2), Vector2i(2, 3)]
const BATTLE_GARRISON := 14
const ELITE_GARRISON := 18
const BOSS_GARRISON := 20
const ELITE_VETERANS := 1.5
const BATTLE_TIME := 300.0
const ELITE_TIME := 360.0
const BOSS_TIME := 720.0

# Nemeses each kind of fight can field, drawn from those still at large.
const NEMESIS_SLOTS := {BATTLE: 1, ELITE: 2, BOSS: 2}

const REST_HEAL := 40
const RECRUIT_ALLIES := 8
const ELITE_CAPTAINS := 1


class MapNode:
	var floor_index: int
	var index: int
	var kind: String
	var board := Vector2i.ZERO
	var reward := ''     # the status this node's boon offer favours
	var seed_value := 0
	var children: Array = []

	func _init(f: int, i: int, k: String) -> void:
		floor_index = f
		index = i
		kind = k

	func name() -> String:
		return KIND_NAMES[kind]

	## `board` and `garrison`, when given, override the node's own.
	func mission(board_override: Variant = null, garrison_override: Variant = null) -> Game.Mission:
		var m := Game.Mission.new()
		if kind == BOSS:
			m.garrison = BOSS_GARRISON
			m.time_limit = BOSS_TIME
			m.warlord = true
		elif kind == ELITE:
			m.cols = board.x
			m.rows = board.y
			m.garrison = ELITE_GARRISON + floor_index
			m.time_limit = ELITE_TIME
			m.veteran_scale = ELITE_VETERANS
		else:
			m.cols = board.x
			m.rows = board.y
			m.garrison = BATTLE_GARRISON + floor_index
			m.time_limit = BATTLE_TIME
		if board_override != null:
			m.cols = board_override.x
			m.rows = board_override.y
		if garrison_override != null:
			m.garrison = garrison_override
		return m

	## One line describing the fight and one describing the reward.
	func summary(board_override: Variant = null, garrison_override: Variant = null) -> Array:
		if kind == REST:
			return ['No fight', 'Recover %d HP or recruit' % REST_HEAL]
		var m := mission(board_override, garrison_override)
		var fight := '%dx%d, %d/chamber, %d:00' % [m.cols, m.rows, m.garrison, int(m.time_limit) / 60]
		if kind == BOSS:
			return [fight, 'A Warlord. Win the run']
		var reward_text := '%s boon' % Defs.STATUS_NAMES[reward]
		if kind == ELITE:
			reward_text += ' + %d captain' % ELITE_CAPTAINS
		return [fight, reward_text]


## A non-boon reward option.
class Choice:
	var key: String
	var name: String
	var text: String
	var slot := ''

	func _init(k: String, n: String, t: String) -> void:
		key = k
		name = n
		text = t


class RunStats:
	var missions := 0
	var time := 0.0
	var defeated := 0
	var damage_taken := 0


static var REST_CHOICES: Array = [
	Choice.new('heal', 'Rest', 'Recover %d HP' % REST_HEAL),
	Choice.new('recruit', 'Recruit', '+%d allies and +1 captain' % RECRUIT_ALLIES),
]

var board_override: Variant
var garrison_override: Variant
var rng: Rng
var floors: Array
var path: Array = []           # nodes taken so far
var node: MapNode = null          # the node being played
var hp: float = Defs.PLAYER_HP
var boons := {}
var upgrades := {}
var allies := Defs.ALLY_RESERVE
var captains := Defs.CAPTAIN_RESERVE
var stats := RunStats.new()
var usage := {}                # damage dealt with each weapon over the run, which nemeses learn to counter
var nemeses: Array = []        # Defs.Nemesis records of Commanders that fled and are still at large
var outcome := ''              # 'won' or 'lost' once the run is over
var lost_to: MapNode = null
var offer: Array = []
var reward_title := ''
var taken: Array = []


## `board` and `garrison` override every fight's, for trying the run quickly on tiny fortresses.
func _init(seed_value: Variant = null, board: Variant = null, garrison: Variant = null) -> void:
	board_override = board
	garrison_override = garrison
	rng = Rng.new(seed_value)
	floors = build_floors(rng)
	_offer_boons('Choose a starting boon')


## Floors of nodes, linked so every node is reachable, every non-boss node leads on, and no paths cross.
static func build_floors(r: Rng) -> Array:
	var result := []
	for f in FLOOR_KINDS.size():
		var kinds: Array = FLOOR_KINDS[f]
		var width := 1 if kinds == [BOSS] else r.randint(FLOOR_WIDTH.x, FLOOR_WIDTH.y)
		var nodes := []
		for i in width:
			nodes.append(MapNode.new(f, i, r.choice(kinds)))
		if f == 2 and not nodes.any(func(n): return n.kind == REST):
			r.choice(nodes).kind = REST
		result.append(nodes)
	for f in result.size() - 1:
		var lower: Array = result[f]
		var upper: Array = result[f + 1]
		var a := lower.size()
		var b := upper.size()
		# Node i covers the slice of the next floor it sits under; neighbouring slices share at most an end,
		# which is what keeps paths from crossing.
		var spans := []
		for i in a:
			spans.append([i * b / a, ceili((i + 1) * b / float(a)) - 1])
		for i in a - 1:
			# Where two slices don't touch, either may reach over to the other's nearest node and still not cross.
			if spans[i][1] + 1 == spans[i + 1][0] and r.random() < BRANCH_CHANCE:
				if r.random() < 0.5:
					spans[i][1] += 1
				else:
					spans[i + 1][0] -= 1
		for i in a:
			lower[i].children = upper.slice(spans[i][0], spans[i][1] + 1)
	for nodes in result:
		for n in nodes:
			n.seed_value = r.randrange(1 << 30)
			if n.kind == BATTLE or n.kind == ELITE:
				n.board = r.choice(ELITE_BOARDS if n.kind == ELITE else BATTLE_BOARDS)
				n.reward = r.choice(Defs.STATUSES)
	return result


# ------------------------------------------------------------------ map

func floor_number() -> int:
	return path.size()


func summary(n: MapNode) -> Array:
	return n.summary(board_override, garrison_override)


func choices() -> Array:
	return floors[0] if path.is_empty() else path[-1].children


## Pick the next node on the map.
func choose(index: int) -> void:
	if state() != 'map' or index < 0 or index >= choices().size():
		return
	var n: MapNode = choices()[index]
	path.append(n)
	node = n
	if n.kind == REST:
		offer = REST_CHOICES.duplicate()
		reward_title = 'Rest stop'


func state() -> String:
	if outcome != '':
		return outcome
	if not offer.is_empty():
		return 'reward'
	if node != null:
		return 'mission'
	return 'map'


# -------------------------------------------------------------- mission

## The Game for the current node, carrying the run's HP, boons and army into it.
func start() -> Game:
	var m := node.mission(board_override, garrison_override)
	m.allies = allies
	m.captains = captains
	var slots := mini(NEMESIS_SLOTS.get(node.kind, 0), nemeses.size())
	m.nemeses = rng.sample(nemeses, slots) if slots else []
	var game := Game.new(node.seed_value, m)
	game.usage = usage.duplicate()
	game.player.hp = hp
	game.boons = boons.duplicate()
	game.upgrades = upgrades.duplicate()
	game.add_log('Floor %d: %s' % [floor_number(), node.name()], 'title')
	return game


## Take the result of the current node's mission.
func finish(game: Game) -> void:
	var n := node
	stats.missions += 1
	stats.time += game.time
	stats.defeated += game.stats.defeated
	stats.damage_taken += game.stats.damage_taken
	usage = game.usage.duplicate()
	if game.state != 'victory':
		lost_to = n
		outcome = 'lost'
		return
	hp = game.player.hp
	allies = game.reserve + game.allies.filter(func(a): return a.alive and a.kind == Defs.ALLY).size()
	captains = game.captains_spare + game.rooms.values().filter(
			func(r): return r.captain and r.captain.alive).size()
	node = null
	_update_nemeses(game)
	if n.kind == BOSS:
		outcome = 'won'
		return
	if n.kind == ELITE:
		captains += ELITE_CAPTAINS
	_offer_boons('%s won: choose a boon' % n.name(), n.reward)


func _update_nemeses(game: Game) -> void:
	nemeses = nemeses.filter(func(n): return not (n in game.slain))
	for n in game.escaped:
		if n in nemeses:
			continue
		var taken_names := nemeses.map(func(o): return o.name)
		if n.name in taken_names:
			var free := Defs.NEMESIS_NAMES.filter(func(nm): return not (nm in taken_names))
			n.name = rng.choice(free if not free.is_empty() else Defs.NEMESIS_NAMES)
		nemeses.append(n)


# -------------------------------------------------------------- rewards

func _offer_boons(title: String, status := '') -> void:
	offer = Defs.draw_boons(rng, boons, upgrades, status)
	reward_title = title


func replaces(reward: Variant) -> Variant:
	return boons.get(reward.slot) if reward.slot != '' else null


## Take one of the offered rewards.
func pick(index: int) -> void:
	if index < 0 or index >= offer.size():
		return
	var reward: Variant = offer[index]
	if reward is Choice:
		if reward.key == 'heal':
			hp = minf(Defs.PLAYER_HP, hp + REST_HEAL)
		else:
			allies += RECRUIT_ALLIES
			captains += 1
		node = null
	elif reward.slot != '':
		boons[reward.slot] = reward
	else:
		upgrades[reward.key] = true
	taken.append(reward.name)
	offer = []
