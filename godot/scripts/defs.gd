class_name Defs
extends RefCounted
## Tuning constants and data tables. Positions and distances are in "visual units": the field is
## FIELD_W wide and FIELD_H * ASPECT tall, kept from the terminal prototype so all tuning carries over.

const ASPECT := 2.0
const FIELD_W := 72
const FIELD_H := 26

const PLAYER_HP := 100
const PLAYER_SPEED := 16.0
const COMBO_WINDOW := 0.55
const ATTACK_BUFFER := 0.2
const ARROW_SPEED := 60.0
const ARROW_STEP := 0.5

const ENEMY_COUNT := 30
const REINFORCE_THRESHOLD := 15
const REINFORCE_WARNING := 2.5
const REINFORCE_GROUP := 6
const REINFORCE_MIN_DISTANCE := 20.0
const WAVE_HP_GROWTH := 0.06
const WAVE_SPEED_GROWTH := 0.03
const WAVE_SCALE_CAP := 10
const ENEMY_HP := 54
const INITIAL_VETERANS := 6
const VETERAN_CHANCE := [0.20, 0.05, 0.50]
const MAX_ATTACKERS := 3
const ENEMY_ATTACK_GAP := 0.5
const SQUAD_ROLES := [['flank', -1], ['line', 1], ['guard', 1], ['line', 1], ['flank', 1]]
const MAX_ENGAGED := 4
const ENGAGE_GAP := 0.3
const ENGAGE_TIMEOUT := 4.0
const LINE_RANGE := 7.0
const FLANK_RANGE := 8.0
const FLANK_ANGLE := 100.0
const RING_RANGE := 8.0
const GUARD_RANGE := 4.0
const FORMATION_SPACING := 2.3
const RETREAT_FACTOR := 0.3
const ROUT_FRACTION := 0.4
const GUARD_AGGRO := 9.0
const COMMANDER_AGGRO := 12.0
const SKIRMISH_RANGE := 5.0
const SEPARATION_FACTOR := 1.18
const SEPARATION_STRENGTH := 18.0
const PLAYER_PERSONAL_SPACE := 1.9
const KNOCKBACK_DECAY := 7.0
const CORPSE_TIME := 1.6
const END_SCREEN_DELAY := 1.2

const PERK_POOL := ['gate', 'barracks', 'armory', 'keep', 'tower', 'fort']
const PERK_NOUNS := {'gate': 'Gate', 'barracks': 'Barracks', 'armory': 'Armory', 'keep': 'Keep',
		'tower': 'Tower', 'fort': 'Fort'}
const MAX_BOARD_SIDE := 5
const PERK_TEXT := {
	'camp': 'HQ: sends allies next door',
	'gate': 'halves waves next door',
	'barracks': '+2 allies in every squad',
	'armory': 'strips Veteran armour nearby',
	'keep': 'Commanders nearby +50% dmg',
	'tower': '+10s warning before attacks',
	'fort': 'shields your chambers nearby',
}
const GARRISON_REGEN := 0.015
const GARRISON_REFILL := 4.0
const ENTRY_CLEARANCE := 8.0

const ALLY_FIRST := 2.0
const ALLY_INTERVAL := 12.0
const ALLY_SQUAD := 3
const BARRACKS_SQUAD_BONUS := 2
const ALLY_KNOCKBACK := 0.8
const ALLY_STAGGER := 0.25
const CAPTAIN_KNOCKBACK := 2.0
const CAPTAIN_STAGGER := 0.6
const ALLY_RESERVE := 24
const CAPTAIN_RESERVE := 4
const CAPTAIN_SIEGE_DAMAGE := 1.0
const ALLY_FOCUS_RANGE := 8.0

const ASSAULT_FIRST := 45.0
const ASSAULT_INTERVAL := [40.0, 60.0]
const ASSAULT_RETRY := 5.0
const ASSAULT_WARNING := 20.0
const ASSAULT_WARNING_MIN := 12.0
const MAX_ASSAULTS := 2
const ASSAULT_TEMPO_REFERENCE := 600.0
const ASSAULT_TEMPO_MIN := 0.5
const TOWER_WARNING_BONUS := 10.0
const ASSAULT_SIZE := 18
const KEEP_COMMANDER_DAMAGE := 1.5
const BURN_TICK := 0.5
const BURN_TICK_DAMAGE := 3
const BURN_TIME := 4.0
const BURN_SPREAD := 4.0
const WILDFIRE_TIME := 6.0
const WILDFIRE_SPREAD := 6.5
const CHILL_TIME := 3.0
const CHILL_SLOW := 0.2
const CHILL_MAX := 3
const FREEZE_TIME := 1.5
const DEEP_FREEZE_MAX := 2
const DEEP_FREEZE_TIME := 2.5
const SHATTER_BONUS := 0.5
const SHOCK_DAMAGE := 12
const SHOCK_JUMPS := 2
const SHOCK_RANGE := 6.0
const CONDUCTOR_JUMPS := 4
const CONDUCTOR_RANGE := 8.0
const OVERLOAD_DAMAGE := 20
const OVERLOAD_RADIUS := 4.0
const ARC_TIME := 0.2
const WARLORD_HP := 3
const WARLORD_RETREATS := [0.6, 0.3]   # HP fractions at which the Warlord falls back to a hostile chamber next door
const FLEE_HP := 0.3            # a Commander this badly hurt may run for a doorway
const FLEE_CHANCE := 0.3
const NEMESIS_FLEE_CHANCE := 0.5
const FLEE_SPEED := 8.0
const FLEE_EXIT := 1.5          # reaching this close to the doorway gets it away
const NEMESIS_MAX_RANK := 3
const NEMESIS_HP := 0.3         # extra Commander HP per rank
const TRAIT_CHANCE := 0.75      # chance a chamber's Commander and Veterans are drilled against one weapon
const RESIST_DAMAGE := 0.5
const ENEMY_TURN_RATE := 4.0
const BACKSTAB_COS := 0.5
const BACKSTAB_DAMAGE := 2.0
const POISON_TICK := 0.5
const POISON_TICK_DAMAGE := 1
const POISON_TIME := 5.0
const POISON_MAX := 5
const VIRULENCE_MAX := 10
const ROOT_TIME := 1.5
const ROOT_BONUS := 1.25
const DEEP_ROOTS_TIME := 2.5
const DEEP_ROOTS_BONUS := 1.5
const CRIT_CHANCE := 0.05
const CRIT_DAMAGE := 2.0
const KEEN_EYE_CHANCE := 0.10
const FINISHER_POTENCY := 2
const DOOR_HALF_WIDTH := 2
const DOOR_HALF_HEIGHT := 1
const DOOR_DIRS := {'N': Vector2i(0, -1), 'S': Vector2i(0, 1), 'W': Vector2i(-1, 0), 'E': Vector2i(1, 0)}
const OPPOSITE := {'N': 'S', 'S': 'N', 'W': 'E', 'E': 'W'}
const SIDE_NAMES := {'N': 'north', 'S': 'south', 'W': 'west', 'E': 'east'}
const LINE_POINT_BLANK := 3.0

const STATUSES := ['burn', 'chill', 'shock', 'poison', 'nature']
const STATUS_NAMES := {'burn': 'Burn', 'chill': 'Chill', 'shock': 'Shock', 'poison': 'Poison', 'nature': 'Nature'}
const STATUS_SHORT := {'burn': 'Brn', 'chill': 'Chl', 'shock': 'Shk', 'poison': 'Psn', 'nature': 'Nat'}
const SLOTS := ['light', 'finisher', 'musou']
const SLOT_NAMES := {'light': 'Lights', 'finisher': 'Finishers', 'musou': 'Musou'}
const SLOT_TEXT := {'light': 'Lights', 'finisher': 'C3 and C4 finishers (double dose)', 'musou': 'Musou'}
const STATUS_TEXT := {'burn': 'burn (damage over time, spreads on death)',
		'chill': 'chill (slows; 3 stacks freeze; finishers shatter)',
		'shock': 'shock (arcs to 2 nearby foes)',
		'poison': 'poison (stacking damage over time, up to 5)',
		'nature': 'root (holds foes in place; +25% damage to them)'}
const BOON_CHOICES := 3

# Each weapon has one trait that blunts it: a resisting foe takes half damage from it and is not staggered by it.
const WEAKNESS := {'Sword': 'plated', 'Spear': 'parrying', 'Axe': 'nimble', 'Bow': 'shielded', 'Daggers': 'watchful',
		'Magic': 'warded'}
const TRAITS := ['plated', 'parrying', 'nimble', 'shielded', 'watchful', 'warded']
const TRAIT_WEAPON := {'plated': 'Sword', 'parrying': 'Spear', 'nimble': 'Axe', 'shielded': 'Bow',
		'watchful': 'Daggers', 'warded': 'Magic'}
const TRAIT_NAMES := {'plated': 'Plated', 'parrying': 'Parrying', 'nimble': 'Nimble', 'shielded': 'Shielded',
		'watchful': 'Watchful', 'warded': 'Warded'}
const TRAIT_TEXT := {'plated': 'Sword glances off plate',
		'parrying': 'parries Spear thrusts',
		'nimble': 'sidesteps slow Axe blows',
		'shielded': 'blocks arrows from the front',
		'watchful': 'never shows its back to Daggers',
		'warded': 'wards against Magic'}
const EPITHETS := {'plated': 'Ironclad', 'parrying': 'Parrier', 'nimble': 'Quick', 'shielded': 'Shieldbearer',
		'watchful': 'Wary', 'warded': 'Spellproof'}
const NEMESIS_NAMES := ['Brask', 'Morvane', 'Hadrek', 'Sorrel', 'Vesk', 'Ottar', 'Durn', 'Ilsa', 'Fenwick', 'Garro',
		'Tamsin', 'Corvo', 'Rhun', 'Yarrow', 'Belka', 'Oskar']

const DIRECTION_NAMES := {
	Vector2i(0, -1): 'N', Vector2i(1, -1): 'NE', Vector2i(1, 0): 'E', Vector2i(1, 1): 'SE',
	Vector2i(0, 1): 'S', Vector2i(-1, 1): 'SW', Vector2i(-1, 0): 'W', Vector2i(-1, -1): 'NW',
}


class AttackSpec:
	var name: String
	var shape: String         # arc, circle, line (thrust) or arrow (projectiles)
	var reach: float
	var half_angle: float     # degrees, arcs only
	var damage: int
	var knockback: float
	var stagger: float
	var startup: float
	var recovery: float
	var meter_per_hit: float
	var move_factor: float
	var effect_time: float
	var hitstop: float
	var kind := 'light'       # light | heavy | musou | enemy
	var width := 0.0
	var dash := 0.0
	var repeat := 1
	var interval := 0.0
	var finale: AttackSpec = null
	var rays := 1
	var spin := 0.0
	var offset := 0.0
	var blink := 0.0
	var arrows := 0
	var spread := 0.0
	var pierce := false

	func phases() -> int:
		return repeat + (1 if finale else 0)

	func duration() -> float:
		var last: AttackSpec = finale if finale else self
		return startup + (phases() - 1) * interval + last.recovery


class Weapon:
	var name: String
	var lights: Array
	var finishers: Array      # finishers[n] is the heavy used after n lights; finishers[0] is the plain heavy
	var musou: AttackSpec
	var icon: String

	func _init(n: String, l: Array, f: Array, m: AttackSpec, i: String) -> void:
		name = n
		lights = l
		finishers = f
		musou = m
		icon = i


class Boon:
	var key: String
	var name: String
	var text: String
	var slot := ''            # light | finisher | musou for status boons; empty for upgrades and duos
	var status := ''
	var requires: Array = []

	func _init(k: String, n: String, t: String, s := '', st := '', r: Array = []) -> void:
		key = k
		name = n
		text = t
		slot = s
		status = st
		requires = r


## A Commander that ran from you and comes back in a later mission, drilled against your favourite weapons.
class Nemesis:
	var name: String
	var rank := 1
	var traits: Array = []
	var origin := ''     # the chamber it last fled from

	func _init(n: String, r := 1, o := '') -> void:
		name = n
		rank = r
		origin = o

	func title() -> String:
		return '%s the %s' % [name, EPITHETS[traits[0]]] if not traits.is_empty() else name


class EnemyType:
	var name: String
	var hp: int
	var speed: Vector2        # (min, max)
	var damage: int
	var reach: float
	var hit_range: float
	var windup: float
	var cooldown: Vector2
	var knockback_taken: float
	var stagger_threshold: float
	var radius: float
	var meter_on_kill: float
	var uses_attack_slot: bool


static func spec(name: String, shape: String, reach: float, half_angle: float, damage: int, knockback: float,
		stagger: float, startup: float, recovery: float, meter: float, move_factor: float, effect_time: float,
		hitstop: float, opts := {}) -> AttackSpec:
	var s := AttackSpec.new()
	s.name = name
	s.shape = shape
	s.reach = reach
	s.half_angle = half_angle
	s.damage = damage
	s.knockback = knockback
	s.stagger = stagger
	s.startup = startup
	s.recovery = recovery
	s.meter_per_hit = meter
	s.move_factor = move_factor
	s.effect_time = effect_time
	s.hitstop = hitstop
	for k in opts:
		s.set(k, opts[k])
	return s


static func enemy_type(name: String, hp: int, speed: Vector2, damage: int, reach: float, hit_range: float,
		windup: float, cooldown: Vector2, knockback_taken: float, stagger_threshold: float, radius: float,
		meter_on_kill: float, uses_attack_slot: bool) -> EnemyType:
	var t := EnemyType.new()
	t.name = name
	t.hp = hp
	t.speed = speed
	t.damage = damage
	t.reach = reach
	t.hit_range = hit_range
	t.windup = windup
	t.cooldown = cooldown
	t.knockback_taken = knockback_taken
	t.stagger_threshold = stagger_threshold
	t.radius = radius
	t.meter_on_kill = meter_on_kill
	t.uses_attack_slot = uses_attack_slot
	return t


static var LIGHT_1 := spec('Light', 'arc', 6.5, 50, 12, 2.5, 0.35, 0.0, 0.16, 0.6, 0.6, 0.16, 0.0)
static var LIGHT_2 := spec('Combo 2', 'arc', 8.0, 75, 18, 4.5, 0.5, 0.0, 0.30, 0.8, 0.5, 0.2, 0.03)
static var LIGHT_3 := spec('Combo 3', 'arc', 8.5, 100, 22, 6.0, 0.6, 0.0, 0.34, 0.9, 0.5, 0.22, 0.04)
static var HEAVY := spec('Heavy', 'arc', 11.5, 70, 26, 10.0, 0.9, 0.2, 0.55, 1.0, 0.25, 0.3, 0.08, {kind = 'heavy'})
static var RISING_GALE := spec('Rising Gale', 'circle', 7.5, 180, 24, 7.0, 1.0, 0.12, 0.5, 1.0, 0.3, 0.3, 0.06,
		{kind = 'heavy'})
static var DASH_STRIKE := spec('Dash Strike', 'line', 10.0, 0, 38, 9.0, 1.0, 0.1, 0.5, 1.2, 0.0, 0.25, 0.08,
		{kind = 'heavy', width = 2.2, dash = 7.0})
static var WHIRLWIND := spec('Whirlwind', 'circle', 8.0, 180, 20, 1.5, 0.9, 0.1, 0.45, 0.6, 0.5, 0.18, 0.03,
		{kind = 'heavy', repeat = 4, interval = 0.15})
static var FINAL_CUT := spec('Final Cut', 'circle', 16.0, 180, 90, 16.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.6, 0.15,
		{kind = 'musou'})
static var THOUSAND_CUTS := spec('THOUSAND CUTS', 'line', 8.0, 0, 35, 6.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.25, 0.05,
		{kind = 'musou', width = 3.0, dash = 5.0, repeat = 5, interval = 0.18, finale = FINAL_CUT})

static var THRUST := spec('Thrust', 'line', 10.0, 0, 14, 3.0, 0.4, 0.0, 0.15, 0.7, 0.7, 0.14, 0.0, {width = 1.3})
static var LUNGE := spec('Lunge', 'line', 13.0, 0, 30, 5.5, 0.55, 0.05, 0.30, 0.9, 0.4, 0.2, 0.03,
		{width = 1.6, dash = 3.0})
static var SKEWER := spec('Skewer', 'line', 18.0, 0, 48, 5.0, 0.9, 0.2, 0.45, 1.0, 0.25, 0.3, 0.08,
		{kind = 'heavy', width = 2.6})
static var SPEAR_SWEEP := spec('Sweep', 'arc', 10.0, 160, 22, 6.0, 0.85, 0.1, 0.45, 1.0, 0.3, 0.25, 0.05,
		{kind = 'heavy'})
static var FLURRY := spec('Flurry', 'line', 11.0, 0, 12, 1.0, 0.5, 0.05, 0.35, 0.4, 0.2, 0.1, 0.02,
		{kind = 'heavy', width = 1.6, repeat = 6, interval = 0.08})
static var POLE_VAULT := spec('Pole Vault', 'circle', 10.0, 180, 48, 11.0, 1.2, 0.25, 0.55, 1.3, 0.0, 0.3, 0.1,
		{kind = 'heavy', dash = 5.0})
static var DRAGON_CHARGE := spec('DRAGON CHARGE', 'line', 30.0, 0, 75, 14.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.5, 0.1,
		{kind = 'musou', width = 4.5, dash = 26.0, repeat = 2, interval = 0.45})

static var CHOP := spec('Chop', 'arc', 7.5, 65, 20, 5.5, 0.6, 0.12, 0.32, 1.0, 0.4, 0.2, 0.04)
static var CLEAVE := spec('Cleave', 'arc', 8.5, 110, 28, 8.0, 0.85, 0.15, 0.5, 1.2, 0.3, 0.25, 0.06)
static var OVERHEAD := spec('Overhead', 'arc', 9.0, 45, 40, 10.0, 1.0, 0.2, 0.55, 1.4, 0.2, 0.25, 0.08)
static var CYCLONE := spec('Cyclone', 'circle', 8.5, 180, 22, 2.5, 0.9, 0.15, 0.55, 0.9, 0.6, 0.22, 0.05,
		{kind = 'heavy', repeat = 3, interval = 0.22})
static var AXE_THROW := spec('Axe Throw', 'arrow', 28.0, 0, 45, 8.0, 1.0, 0.2, 0.55, 1.2, 0.3, 0.0, 0.06,
		{kind = 'heavy', width = 0.5, arrows = 1, pierce = true})
static var FISSURE := spec('Fissure', 'line', 26.0, 0, 55, 12.0, 1.2, 0.45, 0.75, 1.4, 0.0, 0.4, 0.12,
		{kind = 'heavy', width = 2.5})
static var EARTHSHAKER := spec('Earthshaker', 'circle', 10.5, 180, 40, 13.0, 1.2, 0.45, 0.75, 1.5, 0.1, 0.35, 0.12,
		{kind = 'heavy'})
static var EARTHSPLITTER := spec('EARTHSPLITTER', 'line', 26.0, 0, 80, 18.0, 1.6, 0.0, 0.7, 0.0, 0.0, 0.6, 0.15,
		{kind = 'musou', width = 2.5, rays = 8, repeat = 2, interval = 0.4})

static var SHOT := spec('Shot', 'arrow', 32.0, 0, 18, 3.5, 0.4, 0.0, 0.2, 0.6, 0.8, 0.0, 0.0,
		{width = 0.5, arrows = 1, pierce = true})
static var SPREAD := spec('Spread', 'arrow', 26.0, 0, 16, 4.0, 0.45, 0.0, 0.35, 0.5, 0.7, 0.0, 0.0,
		{width = 0.5, arrows = 5, spread = 20})
static var POWER_SHOT := spec('Power Shot', 'arrow', 45.0, 0, 50, 7.0, 0.9, 0.3, 0.45, 1.0, 0.3, 0.0, 0.06,
		{kind = 'heavy', width = 1.8, arrows = 1, pierce = true})
static var BACKSTEP_SHOT := spec('Backstep Shot', 'arrow', 26.0, 0, 20, 4.5, 0.5, 0.05, 0.35, 0.5, 0.0, 0.0, 0.03,
		{kind = 'heavy', width = 0.5, arrows = 5, spread = 25, dash = -6.0})
static var RAPID_FIRE := spec('Rapid Fire', 'arrow', 32.0, 0, 14, 1.5, 0.35, 0.05, 0.35, 0.4, 0.3, 0.0, 0.0,
		{kind = 'heavy', width = 0.5, arrows = 2, spread = 4, repeat = 6, interval = 0.08})
static var SCATTER_VOLLEY := spec('Scatter Volley', 'arrow', 30.0, 0, 22, 5.0, 0.9, 0.2, 0.55, 0.6, 0.2, 0.0, 0.05,
		{kind = 'heavy', width = 0.5, arrows = 9, spread = 40, pierce = true})
static var ARROW_STORM := spec('ARROW STORM', 'arrow', 34.0, 0, 40, 8.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.5, 0.1,
		{kind = 'musou', width = 0.5, arrows = 16, spread = 360, pierce = true, repeat = 4, interval = 0.15,
		spin = 11.25})

static var TWIN_SLASH := spec('Twin Slash', 'arc', 5.5, 60, 8, 1.5, 0.3, 0.0, 0.10, 0.45, 0.85, 0.12, 0.0,
		{repeat = 2, interval = 0.06})
static var CROSS_CUT := spec('Cross Cut', 'arc', 6.0, 90, 10, 4.0, 0.45, 0.0, 0.18, 0.55, 0.8, 0.15, 0.03,
		{repeat = 2, interval = 0.07})
static var AMBUSH := spec('Ambush', 'arc', 4.5, 50, 30, 5.0, 1.0, 0.08, 0.30, 1.0, 0.0, 0.2, 0.08,
		{kind = 'heavy', blink = 12.0})
static var BLADE_DANCE := spec('Blade Dance', 'circle', 6.5, 180, 9, 1.0, 0.6, 0.05, 0.35, 0.5, 0.7, 0.12, 0.02,
		{kind = 'heavy', repeat = 5, interval = 0.08})
static var FAN_OF_KNIVES := spec('Fan of Knives', 'arrow', 20.0, 0, 18, 3.0, 0.6, 0.1, 0.35, 0.6, 0.3, 0.0, 0.03,
		{kind = 'heavy', width = 0.5, arrows = 7, spread = 35})
static var EVISCERATE_END := spec('Eviscerate', 'arc', 7.5, 80, 45, 10.0, 1.2, 0.0, 0.45, 1.2, 0.0, 0.3, 0.1,
		{kind = 'heavy'})
static var EVISCERATE := spec('Eviscerate', 'line', 8.0, 0, 10, 0.8, 0.5, 0.1, 0.45, 0.4, 0.2, 0.1, 0.02,
		{kind = 'heavy', width = 1.6, repeat = 6, interval = 0.06, finale = EVISCERATE_END})
static var SHADOW_STORM_END := spec('Final Shadow', 'circle', 12.0, 180, 70, 14.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.5,
		0.12, {kind = 'musou'})
static var SHADOW_STORM := spec('SHADOW STORM', 'circle', 7.5, 180, 20, 4.0, 1.6, 0.0, 0.5, 0.0, 0.0, 0.15, 0.04,
		{kind = 'musou', dash = 2.2, repeat = 12, interval = 0.09, finale = SHADOW_STORM_END})

static var FIREBOLT := spec('Firebolt', 'arrow', 26.0, 0, 15, 3.0, 0.4, 0.06, 0.18, 0.6, 0.6, 0.0, 0.0,
		{width = 0.6, arrows = 1, pierce = true})
static var FIREBALL := spec('Fireball', 'circle', 5.0, 180, 26, 6.0, 0.6, 0.15, 0.35, 0.8, 0.4, 0.25, 0.04,
		{offset = 6.5})
static var METEOR := spec('Meteor', 'circle', 6.5, 180, 55, 12.0, 1.2, 0.55, 0.5, 1.2, 0.2, 0.35, 0.12,
		{kind = 'heavy', offset = 12.0})
# Stagger stays under the Commander's threshold so only Musou can stagger it.
static var FROST_NOVA := spec('Frost Nova', 'circle', 8.0, 180, 16, 3.0, 1.4, 0.1, 0.4, 0.8, 0.3, 0.3, 0.05,
		{kind = 'heavy'})
static var CHAIN_LIGHTNING := spec('Chain Lightning', 'line', 22.0, 0, 18, 2.5, 0.6, 0.15, 0.4, 0.6, 0.2, 0.15,
		0.03, {kind = 'heavy', width = 1.2, repeat = 3, interval = 0.1})
static var BLIZZARD := spec('Blizzard', 'circle', 7.0, 180, 11, 1.0, 0.7, 0.2, 0.4, 0.4, 0.5, 0.18, 0.02,
		{kind = 'heavy', offset = 10.0, repeat = 6, interval = 0.2})
static var CATACLYSM_END := spec('Cataclysm', 'circle', 16.0, 180, 80, 16.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.6, 0.15,
		{kind = 'musou'})
static var CATACLYSM := spec('CATACLYSM', 'circle', 6.0, 180, 50, 10.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.4, 0.1,
		{kind = 'musou', offset = 11.0, rays = 6, repeat = 3, interval = 0.3, spin = 30.0, finale = CATACLYSM_END})

static var SWORD := Weapon.new('Sword', [LIGHT_1, LIGHT_2, LIGHT_3], [HEAVY, RISING_GALE, DASH_STRIKE, WHIRLWIND],
		THOUSAND_CUTS, 'icon_sword')
static var SPEAR := Weapon.new('Spear', [THRUST, THRUST, LUNGE], [SKEWER, SPEAR_SWEEP, FLURRY, POLE_VAULT],
		DRAGON_CHARGE, 'icon_spear')
static var AXE := Weapon.new('Axe', [CHOP, CLEAVE, OVERHEAD], [EARTHSHAKER, CYCLONE, AXE_THROW, FISSURE],
		EARTHSPLITTER, 'icon_axe')
static var BOW := Weapon.new('Bow', [SHOT, SHOT, SPREAD], [POWER_SHOT, BACKSTEP_SHOT, RAPID_FIRE, SCATTER_VOLLEY],
		ARROW_STORM, 'icon_bow')
static var DAGGERS := Weapon.new('Daggers', [TWIN_SLASH, TWIN_SLASH, CROSS_CUT],
		[AMBUSH, BLADE_DANCE, FAN_OF_KNIVES, EVISCERATE], SHADOW_STORM, 'icon_daggers')
static var MAGIC := Weapon.new('Magic', [FIREBOLT, FIREBOLT, FIREBALL],
		[METEOR, FROST_NOVA, CHAIN_LIGHTNING, BLIZZARD], CATACLYSM, 'icon_magic')
static var WEAPONS: Array = [SWORD, SPEAR, AXE, BOW, DAGGERS, MAGIC]
static var SPEC_WEAPON: Dictionary = _spec_weapons()
static var BACKSTABBERS: Dictionary = _with_finales(DAGGERS.lights + DAGGERS.finishers + [DAGGERS.musou])
static var STRONG_FINISHERS: Dictionary = _strong_finishers()

static var COMMANDER_SLAM := spec('Slam', 'circle', 8.0, 180, 14, 0, 0, 0, 0, 0, 0, 0.35, 0, {kind = 'enemy'})
static var OVERLOAD_FX := spec('Overload', 'circle', OVERLOAD_RADIUS, 180, 0, 0, 0, 0, 0, 0, 0, 0.3, 0,
		{kind = 'heavy'})

static var INFANTRY := enemy_type('infantry', ENEMY_HP, Vector2(4.5, 6.5), 3, 2.6, 3.4, 0.45, Vector2(1.8, 3.2),
		1.0, 0.0, 1.1, 1.5, true)
static var VETERAN := enemy_type('veteran', 160, Vector2(3.8, 5.0), 9, 2.8, 3.8, 0.7, Vector2(2.0, 3.0),
		0.45, 0.8, 1.2, 6.0, true)
static var COMMANDER := enemy_type('commander', 600, Vector2(3.4, 3.4), COMMANDER_SLAM.damage, 5.5,
		COMMANDER_SLAM.reach, 0.9, Vector2(2.5, 3.5), 0.12, 1.5, 2.2, 50.0, false)
static var ALLY := enemy_type('ally', 60, Vector2(5.0, 6.0), 8, 2.6, 3.4, 0.4, Vector2(1.0, 1.6),
		1.0, 0.0, 1.1, 0.0, false)
# A notch above a Veteran, well short of a Commander.
static var CAPTAIN := enemy_type('captain', 200, Vector2(4.5, 5.0), 11, 2.8, 3.8, 0.5, Vector2(1.2, 1.8),
		0.4, 0.8, 1.2, 0.0, false)

static var BOONS: Array = _build_boons()


static func _with_finales(tops: Array) -> Dictionary:
	var found := {}
	for top in tops:
		found[top] = true
		if top.finale:
			found[top.finale] = true
	return found


static func _spec_weapons() -> Dictionary:
	var found := {}
	for w in WEAPONS:
		for s in _with_finales(w.lights + w.finishers + [w.musou]):
			found[s] = w
	return found


## Traits against the `count` weapons that have dealt the most damage; random ones make up any shortfall.
static func counter_traits(usage: Dictionary, count: int, rng: Rng) -> Array:
	var used := usage.keys().filter(func(w): return usage[w] > 0)
	used.sort_custom(func(a, b): return usage[a] > usage[b])
	var traits := []
	for w in used.slice(0, count):
		traits.append(WEAKNESS[w])
	var rest := TRAITS.filter(func(t): return not (t in traits))
	return traits + rng.sample(rest, count - traits.size())


static func _strong_finishers() -> Dictionary:
	var tops := []
	for w in WEAPONS:
		tops += w.finishers.slice(2)
	return _with_finales(tops)


static func _build_boons() -> Array:
	var boons := []
	for slot in SLOTS:
		for status in STATUSES:
			boons.append(Boon.new('%s-%s' % [status, slot], '%s %s' % [STATUS_NAMES[status], SLOT_NAMES[slot]],
					'%s %s' % [SLOT_TEXT[slot], STATUS_TEXT[status]], slot, status))
	boons += [
		Boon.new('wildfire', 'Wildfire', 'Burn lasts longer and spreads farther', '', '', ['burn']),
		Boon.new('deep-freeze', 'Deep Freeze', 'Chill freezes at 2 stacks, for longer', '', '', ['chill']),
		Boon.new('conductor', 'Conductor', 'Shock arcs to 4 foes, farther away', '', '', ['shock']),
		Boon.new('thunderfrost', 'Thunderfrost', 'DUO: shattering a foe sends out a shock arc', '', '',
				['chill', 'shock']),
		Boon.new('overload', 'Overload', 'DUO: shock arcs explode on burning foes', '', '', ['burn', 'shock']),
		Boon.new('virulence', 'Virulence', 'Poison stacks up to 10', '', '', ['poison']),
		Boon.new('deep-roots', 'Deep Roots', 'Roots last longer and rooted foes take +50% damage', '', '',
				['nature']),
		Boon.new('blight', 'Blight', 'DUO: poison ticks twice as fast on rooted foes', '', '', ['poison', 'nature']),
		Boon.new('plague', 'Plague', 'DUO: a burning foe that dies spreads its poison with the fire', '', '',
				['burn', 'poison']),
		Boon.new('keen-eye', 'Keen Eye', '+%d%% critical hit chance' % roundi(KEEN_EYE_CHANCE * 100)),
	]
	return boons


## Up to three boons not yet held; a duo comes first when one is available.
## `status` narrows the offer to boons that apply or build on that status, when any are left.
static func draw_boons(rng: Rng, boons: Dictionary, upgrades: Dictionary, status := '') -> Array:
	var owned := {}
	var held := {}
	for b in boons.values():
		owned[b.status] = true
		held[b] = true
	var pool := []
	for b in BOONS:
		if held.has(b) or upgrades.has(b.key):
			continue
		if b.requires.all(func(r): return owned.has(r)):
			pool.append(b)
	if status != '':
		var narrowed := pool.filter(func(b): return b.status == status or status in b.requires)
		if not narrowed.is_empty():
			pool = narrowed
	var duos := pool.filter(func(b): return b.requires.size() > 1)
	var offer := rng.sample(duos, mini(1, duos.size()))
	var rest := pool.filter(func(b): return not (b in offer))
	return offer + rng.sample(rest, mini(BOON_CHOICES - offer.size(), rest.size()))


static func room_name(pos: Vector2i, home: Vector2i, perk: String) -> String:
	if pos == home:
		return 'Camp'
	var d := pos - home
	var parts := []
	if d.y < 0:
		parts.append('North')
	elif d.y > 0:
		parts.append('South')
	if d.x < 0:
		parts.append('West')
	elif d.x > 0:
		parts.append('East')
	var far := 'Far ' if maxi(absi(d.x), absi(d.y)) > 1 else ''
	return '%s%s %s' % [far, '-'.join(parts), PERK_NOUNS[perk]]


## slack widens the test for targets with bodies bigger than one cell.
static func in_area(s: AttackSpec, d: Vector2, aim: Vector2, slack := 0.0) -> bool:
	if s.shape == 'line' or s.shape == 'arrow':
		var along := d.dot(aim)
		var across := absf(d.x * aim.y - d.y * aim.x)
		if s.shape == 'line' and d.length() <= LINE_POINT_BLANK + slack:
			return true
		return -slack <= along and along <= s.reach + slack and across <= s.width + slack
	var dist := d.length()
	if dist - slack > s.reach:
		return false
	if s.shape == 'circle' or dist < 1.0 + slack:
		return true
	var cos_a := d.dot(aim) / dist
	var widen := rad_to_deg(atan2(slack, dist))
	return cos_a >= cos(deg_to_rad(minf(180.0, s.half_angle + widen)))


## Snaps to the centre of the terminal cell a point lies in; hit tests keep the prototype's cell grid.
static func cell_center(p: Vector2) -> Vector2:
	return Vector2(floorf(p.x) + 0.5, (floorf(p.y / ASPECT) + 0.5) * ASPECT)


## Rotates unit vector `facing` towards `goal` by at most `max_turn` radians.
static func turn_towards(facing: Vector2, goal: Vector2, max_turn: float) -> Vector2:
	var current := facing.angle()
	var diff := fposmod(goal.angle() - current + PI, TAU) - PI
	return Vector2.from_angle(current + clampf(diff, -max_turn, max_turn))


static func normalize(v: Vector2) -> Vector2:
	return v / v.length() if v.length() > 1e-9 else Vector2.ZERO
