"""Combat simulation. Pure logic: no curses, so it can be driven by tests."""

import math
import random
from collections import deque
from dataclasses import dataclass, field

# Terminal cells are roughly twice as tall as they are wide. All positions and
# distances live in "visual" units where y is scaled by ASPECT, so circles and
# arcs look round on screen. A cell (col, row) covers x in [col, col+1) and
# y in [row*ASPECT, (row+1)*ASPECT).
ASPECT = 2.0
FPS = 30

PLAYER_HP = 100
PLAYER_SPEED = 16.0
COMBO_WINDOW = 0.55
ATTACK_BUFFER = 0.2
ARROW_SPEED = 60.0
ARROW_STEP = 0.5   # collision substep, smaller than a cell so arrows can't skip a target

ENEMY_COUNT = 30
REINFORCE_THRESHOLD = 15
REINFORCE_WARNING = 2.5
REINFORCE_GROUP = 6
REINFORCE_MIN_DISTANCE = 20.0
WAVE_HP_GROWTH = 0.06
WAVE_SPEED_GROWTH = 0.03
WAVE_SCALE_CAP = 10
ENEMY_HP = 54
INITIAL_VETERANS = 6
VETERAN_CHANCE = (0.20, 0.05, 0.50)   # base, per wave, cap
MAX_ATTACKERS = 3
ENEMY_ATTACK_GAP = 0.5
# Soldiers hold formation and only a few at a time break off to fight the player.
SQUAD_ROLES = (('flank', -1), ('line', 1), ('guard', 1), ('line', 1), ('flank', 1))
MAX_ENGAGED = 4
ENGAGE_GAP = 0.3
ENGAGE_TIMEOUT = 4.0
LINE_RANGE = 7.0
FLANK_RANGE = 8.0
FLANK_ANGLE = 100.0      # degrees either side of the line squads' bearing
RING_RANGE = 8.0
GUARD_RANGE = 4.0
FORMATION_SPACING = 2.3
RETREAT_FACTOR = 0.3    # soldiers give ground slowly, so a charging player crashes into their formation
ROUT_FRACTION = 0.4      # a squad down to this share of its men falls back to the Commander
GUARD_AGGRO = 9.0        # guards join the fight once the player is this close to their Commander
COMMANDER_AGGRO = 12.0
SKIRMISH_RANGE = 5.0     # soldiers break formation to fight allies this close
SEPARATION_FACTOR = 1.18   # separation force reaches this far beyond touching
SEPARATION_STRENGTH = 18.0
PLAYER_PERSONAL_SPACE = 1.9
KNOCKBACK_DECAY = 7.0
CORPSE_TIME = 1.6
END_SCREEN_DELAY = 1.2

PERK_POOL = ('gate', 'barracks', 'armory', 'keep', 'tower', 'fort')
PERK_NOUNS = {'gate': 'Gate', 'barracks': 'Barracks', 'armory': 'Armory', 'keep': 'Keep', 'tower': 'Tower',
              'fort': 'Fort'}
CLASSIC_LAYOUT = (
    ((0, 0), 'keep'), ((1, 0), 'gate'), ((2, 0), 'tower'),
    ((0, 1), 'barracks'), ((2, 1), 'barracks'),
    ((0, 2), 'armory'), ((1, 2), 'gate'), ((2, 2), 'fort'),
)
MAX_BOARD_SIDE = 5
PERK_TEXT = {
    'camp': 'HQ: sends allies next door',
    'gate': 'halves waves next door',
    'barracks': '+2 allies in every squad',
    'armory': 'strips Veteran armour nearby',
    'keep': 'Commanders nearby +50% dmg',
    'tower': '+10s warning before attacks',
    'fort': 'shields your chambers nearby',
}
GARRISON_REGEN = 0.015   # fraction of max HP regained per second while the player is elsewhere
GARRISON_REFILL = 4.0    # while its Commander lives, a garrison brings back one fallen soldier this often while you are away
ENTRY_CLEARANCE = 8.0    # returning to a garrisoned chamber pushes defenders at least this far from the door

ALLY_FIRST = 2.0
ALLY_INTERVAL = 12.0
ALLY_SQUAD = 3
BARRACKS_SQUAD_BONUS = 2
ALLY_KNOCKBACK = 0.8
ALLY_STAGGER = 0.25
CAPTAIN_KNOCKBACK = 2.0
CAPTAIN_STAGGER = 0.6
ALLY_RESERVE = 24     # grunts available for the whole mission; the dead are not replaced
CAPTAIN_RESERVE = 4
CAPTAIN_SIEGE_DAMAGE = 1.0   # HP per second each besieging soldier takes off a captain holding the chamber alone
ALLY_FOCUS_RANGE = 8.0   # allies stick with their target until it dies or gets this far away

ASSAULT_FIRST = 45.0
ASSAULT_INTERVAL = (40.0, 60.0)
ASSAULT_RETRY = 5.0
ASSAULT_WARNING = 20.0
ASSAULT_WARNING_MIN = 12.0
MAX_ASSAULTS = 2
# Timed missions shorter than this scale assault timings down with them, to no less than half.
ASSAULT_TEMPO_REFERENCE = 600.0
ASSAULT_TEMPO_MIN = 0.5
TOWER_WARNING_BONUS = 10.0
ASSAULT_SIZE = 18
KEEP_COMMANDER_DAMAGE = 1.5
BURN_TICK = 0.5
BURN_TICK_DAMAGE = 3
BURN_TIME = 4.0
BURN_SPREAD = 4.0        # a burning soldier that dies sets alight everyone this close
WILDFIRE_TIME = 6.0
WILDFIRE_SPREAD = 6.5
CHILL_TIME = 3.0
CHILL_SLOW = 0.2         # per stack, on movement, attack wind-up and cooldown
CHILL_MAX = 3            # stacks; reaching this freezes the target
FREEZE_TIME = 1.5
DEEP_FREEZE_MAX = 2
DEEP_FREEZE_TIME = 2.5
SHATTER_BONUS = 0.5      # finishers and Musou deal this much extra per Chill stack, consuming the Chill
SHOCK_DAMAGE = 12
SHOCK_JUMPS = 2
SHOCK_RANGE = 6.0
CONDUCTOR_JUMPS = 4
CONDUCTOR_RANGE = 8.0
OVERLOAD_DAMAGE = 20
OVERLOAD_RADIUS = 4.0
ARC_TIME = 0.2
WARLORD_HP = 3
WARLORD_RETREATS = (0.6, 0.3)   # HP fractions at which the Warlord falls back to a hostile chamber next door
FLEE_HP = 0.3            # a Commander this badly hurt may run for a doorway
FLEE_CHANCE = 0.3
NEMESIS_FLEE_CHANCE = 0.5
FLEE_SPEED = 8.0
FLEE_EXIT = 1.5          # reaching this close to the doorway gets it away
NEMESIS_MAX_RANK = 3
NEMESIS_HP = 0.3         # extra Commander HP per rank
TRAIT_CHANCE = 0.75      # chance a chamber's Commander and Veterans are drilled against one weapon
RESIST_DAMAGE = 0.5
ENEMY_TURN_RATE = 4.0    # radians per second; slow enough that a dash past a soldier leaves its back open
BACKSTAB_COS = 0.5       # a hit lands from behind within 60 degrees of the target's back
BACKSTAB_DAMAGE = 2.0
POISON_TICK = 0.5
POISON_TICK_DAMAGE = 1   # per stack
POISON_TIME = 5.0        # refreshed by every new stack
POISON_MAX = 5
VIRULENCE_MAX = 10
ROOT_TIME = 1.5
ROOT_BONUS = 1.25        # damage your hits deal to a rooted enemy
DEEP_ROOTS_TIME = 2.5
DEEP_ROOTS_BONUS = 1.5
CRIT_CHANCE = 0.05
CRIT_DAMAGE = 2.0
KEEN_EYE_CHANCE = 0.10
FINISHER_POTENCY = 2     # Finishers-slot statuses only come from C3 and C4, at this many times the dose
DOOR_HALF_WIDTH = 2    # doorway spans 2*N+1 cells in the top and bottom walls
DOOR_HALF_HEIGHT = 1   # and 2*N+1 rows in the side walls
DOOR_DIRS = {'N': (0, -1), 'S': (0, 1), 'W': (-1, 0), 'E': (1, 0)}
OPPOSITE = {'N': 'S', 'S': 'N', 'W': 'E', 'E': 'W'}
SIDE_NAMES = {'N': 'north', 'S': 'south', 'W': 'west', 'E': 'east'}


@dataclass(frozen=True, eq=False)
class AttackSpec:
    name: str
    shape: str            # 'arc', 'circle', 'line' (thrust) or 'arrow' (projectiles)
    reach: float
    half_angle: float     # degrees, arcs only
    damage: int
    knockback: float      # approximate slide distance in visual units
    stagger: float
    startup: float
    recovery: float
    meter_per_hit: float
    move_factor: float    # movement multiplier while the attack is in progress
    effect_time: float
    hitstop: float
    kind: str = 'light'   # light | heavy | musou | enemy
    width: float = 0.0    # half-width of a line, visual units
    dash: float = 0.0     # player moves this far along the aim (negative = backwards) as it strikes
    repeat: int = 1       # multi-hit attacks strike this many times...
    interval: float = 0.0  # ...this far apart
    finale: 'AttackSpec' = None  # struck one interval after the last repeat
    rays: int = 1         # lines/arcs struck in this many evenly spaced directions at once
    spin: float = 0.0     # degrees each repeat of a volley (or of a multi-ray strike) is rotated by
    offset: float = 0.0   # circles land this far along each ray instead of around the player (spells)
    blink: float = 0.0    # teleports behind the nearest enemy within this range of the aim before striking
    arrows: int = 0
    spread: float = 0.0   # degrees either side of the aim; 360 fires a full ring
    pierce: bool = False


@dataclass(frozen=True)
class Weapon:
    name: str
    lights: tuple     # light-attack combo chain
    finishers: tuple  # finishers[n] is the heavy used after n lights; finishers[0] is the plain heavy
    musou: AttackSpec

    @property
    def heavy(self):
        return self.finishers[0]


LIGHT_1 = AttackSpec('Light', 'arc', 6.5, 50, 12, 2.5, 0.35, 0.0, 0.16, 0.6, 0.6, 0.16, 0.0)
LIGHT_2 = AttackSpec('Combo 2', 'arc', 8.0, 75, 18, 4.5, 0.5, 0.0, 0.30, 0.8, 0.5, 0.2, 0.03)
LIGHT_3 = AttackSpec('Combo 3', 'arc', 8.5, 100, 22, 6.0, 0.6, 0.0, 0.34, 0.9, 0.5, 0.22, 0.04)
HEAVY = AttackSpec('Heavy', 'arc', 11.5, 70, 26, 10.0, 0.9, 0.2, 0.55, 1.0, 0.25, 0.3, 0.08, kind='heavy')
RISING_GALE = AttackSpec('Rising Gale', 'circle', 7.5, 180, 24, 7.0, 1.0, 0.12, 0.5, 1.0, 0.3, 0.3, 0.06,
                         kind='heavy')
DASH_STRIKE = AttackSpec('Dash Strike', 'line', 10.0, 0, 38, 9.0, 1.0, 0.1, 0.5, 1.2, 0.0, 0.25, 0.08,
                         kind='heavy', width=2.2, dash=7.0)
WHIRLWIND = AttackSpec('Whirlwind', 'circle', 8.0, 180, 20, 1.5, 0.9, 0.1, 0.45, 0.6, 0.5, 0.18, 0.03,
                       kind='heavy', repeat=4, interval=0.15)
FINAL_CUT = AttackSpec('Final Cut', 'circle', 16.0, 180, 90, 16.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.6, 0.15, kind='musou')
THOUSAND_CUTS = AttackSpec('THOUSAND CUTS', 'line', 8.0, 0, 35, 6.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.25, 0.05,
                           kind='musou', width=3.0, dash=5.0, repeat=5, interval=0.18, finale=FINAL_CUT)

THRUST = AttackSpec('Thrust', 'line', 10.0, 0, 14, 3.0, 0.4, 0.0, 0.15, 0.7, 0.7, 0.14, 0.0, width=1.3)
LUNGE = AttackSpec('Lunge', 'line', 13.0, 0, 30, 5.5, 0.55, 0.05, 0.30, 0.9, 0.4, 0.2, 0.03,
                   width=1.6, dash=3.0)
SKEWER = AttackSpec('Skewer', 'line', 18.0, 0, 48, 5.0, 0.9, 0.2, 0.45, 1.0, 0.25, 0.3, 0.08,
                    kind='heavy', width=2.6)
SPEAR_SWEEP = AttackSpec('Sweep', 'arc', 10.0, 160, 22, 6.0, 0.85, 0.1, 0.45, 1.0, 0.3, 0.25, 0.05, kind='heavy')
FLURRY = AttackSpec('Flurry', 'line', 11.0, 0, 12, 1.0, 0.5, 0.05, 0.35, 0.4, 0.2, 0.1, 0.02,
                    kind='heavy', width=1.6, repeat=6, interval=0.08)
POLE_VAULT = AttackSpec('Pole Vault', 'circle', 10.0, 180, 48, 11.0, 1.2, 0.25, 0.55, 1.3, 0.0, 0.3, 0.1,
                        kind='heavy', dash=5.0)
DRAGON_CHARGE = AttackSpec('DRAGON CHARGE', 'line', 30.0, 0, 75, 14.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.5, 0.1,
                           kind='musou', width=4.5, dash=26.0, repeat=2, interval=0.45)

CHOP = AttackSpec('Chop', 'arc', 7.5, 65, 20, 5.5, 0.6, 0.12, 0.32, 1.0, 0.4, 0.2, 0.04)
CLEAVE = AttackSpec('Cleave', 'arc', 8.5, 110, 28, 8.0, 0.85, 0.15, 0.5, 1.2, 0.3, 0.25, 0.06)
OVERHEAD = AttackSpec('Overhead', 'arc', 9.0, 45, 40, 10.0, 1.0, 0.2, 0.55, 1.4, 0.2, 0.25, 0.08)
CYCLONE = AttackSpec('Cyclone', 'circle', 8.5, 180, 22, 2.5, 0.9, 0.15, 0.55, 0.9, 0.6, 0.22, 0.05,
                     kind='heavy', repeat=3, interval=0.22)
AXE_THROW = AttackSpec('Axe Throw', 'arrow', 28.0, 0, 45, 8.0, 1.0, 0.2, 0.55, 1.2, 0.3, 0.0, 0.06,
                       kind='heavy', width=0.5, arrows=1, pierce=True)
FISSURE = AttackSpec('Fissure', 'line', 26.0, 0, 55, 12.0, 1.2, 0.45, 0.75, 1.4, 0.0, 0.4, 0.12,
                     kind='heavy', width=2.5)
EARTHSHAKER = AttackSpec('Earthshaker', 'circle', 10.5, 180, 40, 13.0, 1.2, 0.45, 0.75, 1.5, 0.1, 0.35, 0.12,
                         kind='heavy')
EARTHSPLITTER = AttackSpec('EARTHSPLITTER', 'line', 26.0, 0, 80, 18.0, 1.6, 0.0, 0.7, 0.0, 0.0, 0.6, 0.15,
                           kind='musou', width=2.5, rays=8, repeat=2, interval=0.4)

SHOT = AttackSpec('Shot', 'arrow', 32.0, 0, 18, 3.5, 0.4, 0.0, 0.2, 0.6, 0.8, 0.0, 0.0, width=0.5, arrows=1,
                  pierce=True)
SPREAD = AttackSpec('Spread', 'arrow', 26.0, 0, 16, 4.0, 0.45, 0.0, 0.35, 0.5, 0.7, 0.0, 0.0,
                    width=0.5, arrows=5, spread=20)
POWER_SHOT = AttackSpec('Power Shot', 'arrow', 45.0, 0, 50, 7.0, 0.9, 0.3, 0.45, 1.0, 0.3, 0.0, 0.06,
                        kind='heavy', width=1.8, arrows=1, pierce=True)
BACKSTEP_SHOT = AttackSpec('Backstep Shot', 'arrow', 26.0, 0, 20, 4.5, 0.5, 0.05, 0.35, 0.5, 0.0, 0.0, 0.03,
                           kind='heavy', width=0.5, arrows=5, spread=25, dash=-6.0)
RAPID_FIRE = AttackSpec('Rapid Fire', 'arrow', 32.0, 0, 14, 1.5, 0.35, 0.05, 0.35, 0.4, 0.3, 0.0, 0.0,
                        kind='heavy', width=0.5, arrows=2, spread=4, repeat=6, interval=0.08)
SCATTER_VOLLEY = AttackSpec('Scatter Volley', 'arrow', 30.0, 0, 22, 5.0, 0.9, 0.2, 0.55, 0.6, 0.2, 0.0, 0.05,
                            kind='heavy', width=0.5, arrows=9, spread=40, pierce=True)
ARROW_STORM = AttackSpec('ARROW STORM', 'arrow', 34.0, 0, 40, 8.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.5, 0.1,
                         kind='musou', width=0.5, arrows=16, spread=360, pierce=True, repeat=4, interval=0.15,
                         spin=11.25)

TWIN_SLASH = AttackSpec('Twin Slash', 'arc', 5.5, 60, 8, 1.5, 0.3, 0.0, 0.10, 0.45, 0.85, 0.12, 0.0,
                        repeat=2, interval=0.06)
CROSS_CUT = AttackSpec('Cross Cut', 'arc', 6.0, 90, 10, 4.0, 0.45, 0.0, 0.18, 0.55, 0.8, 0.15, 0.03,
                       repeat=2, interval=0.07)
AMBUSH = AttackSpec('Ambush', 'arc', 4.5, 50, 30, 5.0, 1.0, 0.08, 0.30, 1.0, 0.0, 0.2, 0.08,
                    kind='heavy', blink=12.0)
BLADE_DANCE = AttackSpec('Blade Dance', 'circle', 6.5, 180, 9, 1.0, 0.6, 0.05, 0.35, 0.5, 0.7, 0.12, 0.02,
                         kind='heavy', repeat=5, interval=0.08)
FAN_OF_KNIVES = AttackSpec('Fan of Knives', 'arrow', 20.0, 0, 18, 3.0, 0.6, 0.1, 0.35, 0.6, 0.3, 0.0, 0.03,
                           kind='heavy', width=0.5, arrows=7, spread=35)
EVISCERATE_END = AttackSpec('Eviscerate', 'arc', 7.5, 80, 45, 10.0, 1.2, 0.0, 0.45, 1.2, 0.0, 0.3, 0.1,
                            kind='heavy')
EVISCERATE = AttackSpec('Eviscerate', 'line', 8.0, 0, 10, 0.8, 0.5, 0.1, 0.45, 0.4, 0.2, 0.1, 0.02,
                        kind='heavy', width=1.6, repeat=6, interval=0.06, finale=EVISCERATE_END)
SHADOW_STORM_END = AttackSpec('Final Shadow', 'circle', 12.0, 180, 70, 14.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.5, 0.12,
                              kind='musou')
SHADOW_STORM = AttackSpec('SHADOW STORM', 'circle', 7.5, 180, 20, 4.0, 1.6, 0.0, 0.5, 0.0, 0.0, 0.15, 0.04,
                          kind='musou', dash=2.2, repeat=12, interval=0.09, finale=SHADOW_STORM_END)

FIREBOLT = AttackSpec('Firebolt', 'arrow', 26.0, 0, 15, 3.0, 0.4, 0.06, 0.18, 0.6, 0.6, 0.0, 0.0,
                      width=0.6, arrows=1, pierce=True)
FIREBALL = AttackSpec('Fireball', 'circle', 5.0, 180, 26, 6.0, 0.6, 0.15, 0.35, 0.8, 0.4, 0.25, 0.04, offset=6.5)
METEOR = AttackSpec('Meteor', 'circle', 6.5, 180, 55, 12.0, 1.2, 0.55, 0.5, 1.2, 0.2, 0.35, 0.12,
                    kind='heavy', offset=12.0)
# Stagger stays under the Commander's threshold so only Musou can stagger it.
FROST_NOVA = AttackSpec('Frost Nova', 'circle', 8.0, 180, 16, 3.0, 1.4, 0.1, 0.4, 0.8, 0.3, 0.3, 0.05, kind='heavy')
CHAIN_LIGHTNING = AttackSpec('Chain Lightning', 'line', 22.0, 0, 18, 2.5, 0.6, 0.15, 0.4, 0.6, 0.2, 0.15, 0.03,
                             kind='heavy', width=1.2, repeat=3, interval=0.1)
BLIZZARD = AttackSpec('Blizzard', 'circle', 7.0, 180, 11, 1.0, 0.7, 0.2, 0.4, 0.4, 0.5, 0.18, 0.02,
                      kind='heavy', offset=10.0, repeat=6, interval=0.2)
CATACLYSM_END = AttackSpec('Cataclysm', 'circle', 16.0, 180, 80, 16.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.6, 0.15,
                           kind='musou')
CATACLYSM = AttackSpec('CATACLYSM', 'circle', 6.0, 180, 50, 10.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.4, 0.1,
                       kind='musou', offset=11.0, rays=6, repeat=3, interval=0.3, spin=30.0, finale=CATACLYSM_END)

SWORD = Weapon('Sword', (LIGHT_1, LIGHT_2, LIGHT_3), (HEAVY, RISING_GALE, DASH_STRIKE, WHIRLWIND), THOUSAND_CUTS)
SPEAR = Weapon('Spear', (THRUST, THRUST, LUNGE), (SKEWER, SPEAR_SWEEP, FLURRY, POLE_VAULT), DRAGON_CHARGE)
AXE = Weapon('Axe', (CHOP, CLEAVE, OVERHEAD), (EARTHSHAKER, CYCLONE, AXE_THROW, FISSURE), EARTHSPLITTER)
BOW = Weapon('Bow', (SHOT, SHOT, SPREAD), (POWER_SHOT, BACKSTEP_SHOT, RAPID_FIRE, SCATTER_VOLLEY), ARROW_STORM)
DAGGERS = Weapon('Daggers', (TWIN_SLASH, TWIN_SLASH, CROSS_CUT),
                 (AMBUSH, BLADE_DANCE, FAN_OF_KNIVES, EVISCERATE), SHADOW_STORM)
MAGIC = Weapon('Magic', (FIREBOLT, FIREBOLT, FIREBALL), (METEOR, FROST_NOVA, CHAIN_LIGHTNING, BLIZZARD), CATACLYSM)
WEAPONS = (SWORD, SPEAR, AXE, BOW, DAGGERS, MAGIC)
SPEC_WEAPON = {spec: w for w in WEAPONS for top in w.lights + w.finishers + (w.musou,)
               for spec in (top, top.finale) if spec}
BACKSTABBERS = {spec for top in DAGGERS.lights + DAGGERS.finishers + (DAGGERS.musou,)
                for spec in (top, top.finale) if spec}
STRONG_FINISHERS = {spec for w in WEAPONS for top in w.finishers[2:] for spec in (top, top.finale) if spec}


# Each weapon has one trait that blunts it: a resisting foe takes half damage from it and is not staggered by it.
WEAKNESS = {'Sword': 'plated', 'Spear': 'parrying', 'Axe': 'nimble', 'Bow': 'shielded', 'Daggers': 'watchful',
            'Magic': 'warded'}
TRAITS = tuple(WEAKNESS.values())
TRAIT_WEAPON = {t: w for w, t in WEAKNESS.items()}
TRAIT_NAMES = {'plated': 'Plated', 'parrying': 'Parrying', 'nimble': 'Nimble', 'shielded': 'Shielded',
               'watchful': 'Watchful', 'warded': 'Warded'}
TRAIT_TEXT = {'plated': 'Sword glances off plate',
              'parrying': 'parries Spear thrusts',
              'nimble': 'sidesteps slow Axe blows',
              'shielded': 'blocks arrows from the front',
              'watchful': 'never shows its back to Daggers',
              'warded': 'wards against Magic'}
EPITHETS = {'plated': 'Ironclad', 'parrying': 'Parrier', 'nimble': 'Quick', 'shielded': 'Shieldbearer',
            'watchful': 'Wary', 'warded': 'Spellproof'}
NEMESIS_NAMES = ('Brask', 'Morvane', 'Hadrek', 'Sorrel', 'Vesk', 'Ottar', 'Durn', 'Ilsa', 'Fenwick', 'Garro',
                 'Tamsin', 'Corvo', 'Rhun', 'Yarrow', 'Belka', 'Oskar')


@dataclass(eq=False)
class Nemesis:
    """A Commander that ran from you and comes back in a later mission, drilled against your favourite weapons."""
    name: str
    rank: int = 1
    traits: tuple = ()
    origin: str = ''     # the chamber it last fled from

    @property
    def title(self):
        return f'{self.name} the {EPITHETS[self.traits[0]]}' if self.traits else self.name


def counter_traits(usage, count, rng):
    """Traits against the `count` weapons that have dealt the most damage; random ones make up any shortfall."""
    favourites = sorted((w for w in usage if usage[w] > 0), key=lambda w: -usage[w])[:count]
    traits = [WEAKNESS[w] for w in favourites]
    rest = [t for t in TRAITS if t not in traits]
    return tuple(traits + rng.sample(rest, count - len(traits)))


@dataclass(frozen=True)
class Boon:
    key: str
    name: str
    text: str
    slot: str = None        # light | finisher | musou for status boons; None for upgrades and duos
    status: str = None
    requires: tuple = ()    # statuses you must already apply for it to be offered


STATUSES = ('burn', 'chill', 'shock', 'poison', 'nature')
STATUS_NAMES = {'burn': 'Burn', 'chill': 'Chill', 'shock': 'Shock', 'poison': 'Poison', 'nature': 'Nature'}
SLOT_NAMES = {'light': 'Lights', 'finisher': 'Finishers', 'musou': 'Musou'}
SLOT_TEXT = {'light': 'Lights', 'finisher': 'C3 and C4 finishers (double dose)', 'musou': 'Musou'}
STATUS_TEXT = {'burn': 'burn (damage over time, spreads on death)',
               'chill': 'chill (slows; 3 stacks freeze; finishers shatter)',
               'shock': 'shock (arcs to 2 nearby foes)',
               'poison': 'poison (stacking damage over time, up to 5)',
               'nature': 'root (holds foes in place; +25% damage to them)'}
BOONS = tuple(Boon(f'{status}-{slot}', f'{STATUS_NAMES[status]} {SLOT_NAMES[slot]}',
                   f'{SLOT_TEXT[slot]} {STATUS_TEXT[status]}', slot, status)
              for slot in SLOT_NAMES for status in STATUSES) + (
    Boon('wildfire', 'Wildfire', 'Burn lasts longer and spreads farther', requires=('burn',)),
    Boon('deep-freeze', 'Deep Freeze', 'Chill freezes at 2 stacks, for longer', requires=('chill',)),
    Boon('conductor', 'Conductor', 'Shock arcs to 4 foes, farther away', requires=('shock',)),
    Boon('thunderfrost', 'Thunderfrost', 'DUO: shattering a foe sends out a shock arc', requires=('chill', 'shock')),
    Boon('overload', 'Overload', 'DUO: shock arcs explode on burning foes', requires=('burn', 'shock')),
    Boon('virulence', 'Virulence', 'Poison stacks up to 10', requires=('poison',)),
    Boon('deep-roots', 'Deep Roots', 'Roots last longer and rooted foes take +50% damage', requires=('nature',)),
    Boon('blight', 'Blight', 'DUO: poison ticks twice as fast on rooted foes', requires=('poison', 'nature')),
    Boon('plague', 'Plague', 'DUO: a burning foe that dies spreads its poison with the fire',
         requires=('burn', 'poison')),
    Boon('keen-eye', 'Keen Eye', f'+{round(KEEN_EYE_CHANCE * 100)}% critical hit chance'),
)
BOONS_BY_KEY = {b.key: b for b in BOONS}
BOON_CHOICES = 3


def draw_boons(rng, boons, upgrades, status=None):
    """Up to three boons not yet held; a duo comes first when one is available.

    `status` narrows the offer to boons that apply or build on that status, when any are left.
    """
    owned = {b.status for b in boons.values()}
    held = set(boons.values())
    pool = [b for b in BOONS if b not in held and b.key not in upgrades and set(b.requires) <= owned]
    if status:
        pool = [b for b in pool if status in (b.status, *b.requires)] or pool
    duos = [b for b in pool if len(b.requires) > 1]
    offer = rng.sample(duos, min(1, len(duos)))
    rest = [b for b in pool if b not in offer]
    return offer + rng.sample(rest, min(BOON_CHOICES - len(offer), len(rest)))

COMMANDER_SLAM = AttackSpec('Slam', 'circle', 8.0, 180, 14, 0, 0, 0, 0, 0, 0, 0.35, 0, kind='enemy')
OVERLOAD_FX = AttackSpec('Overload', 'circle', OVERLOAD_RADIUS, 180, 0, 0, 0, 0, 0, 0, 0, 0.3, 0, kind='heavy')


@dataclass(frozen=True)
class EnemyType:
    name: str
    glyph: str
    windup_glyph: str
    hp: int
    speed: tuple
    damage: int
    reach: float              # starts an attack when the player is this close
    hit_range: float          # the swing lands if the player is still this close
    windup: float
    cooldown: tuple
    knockback_taken: float    # multiplier on incoming knockback (also its "weight")
    stagger_threshold: float  # attacks with less stagger than this don't interrupt it
    radius: float             # body radius for spacing and hit detection
    meter_on_kill: float
    uses_attack_slot: bool    # counts against MAX_ATTACKERS / ENEMY_ATTACK_GAP


INFANTRY = EnemyType('infantry', 'e', 'E', ENEMY_HP, (4.5, 6.5), 3, 2.6, 3.4, 0.45, (1.8, 3.2),
                     1.0, 0.0, 1.1, 1.5, True)
VETERAN = EnemyType('veteran', 'v', 'V', 160, (3.8, 5.0), 9, 2.8, 3.8, 0.7, (2.0, 3.0),
                    0.45, 0.8, 1.2, 6.0, True)
COMMANDER = EnemyType('commander', 'C', 'C', 600, (3.4, 3.4), COMMANDER_SLAM.damage, 5.5,
                      COMMANDER_SLAM.reach, 0.9, (2.5, 3.5), 0.12, 1.5, 2.2, 50.0, False)
ALLY = EnemyType('ally', 'a', 'A', 60, (5.0, 6.0), 8, 2.6, 3.4, 0.4, (1.0, 1.6),
                 1.0, 0.0, 1.1, 0.0, False)
# A notch above a Veteran, well short of a Commander.
CAPTAIN = EnemyType('captain', 'K', 'K', 200, (4.5, 5.0), 11, 2.8, 3.8, 0.5, (1.2, 1.8),
                    0.4, 0.8, 1.2, 0.0, False)

DIRECTION_NAMES = {
    (0, -1): 'N', (1, -1): 'NE', (1, 0): 'E', (1, 1): 'SE',
    (0, 1): 'S', (-1, 1): 'SW', (-1, 0): 'W', (-1, -1): 'NW',
}


LINE_POINT_BLANK = 3.0   # lines also hit anything this close, so enemies hugging you are never out of reach


def phases(spec):
    return spec.repeat + (1 if spec.finale else 0)


def duration(spec):
    """How long the attacker is busy."""
    last = spec.finale or spec
    return spec.startup + (phases(spec) - 1) * spec.interval + last.recovery


def rotate(v, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def in_area(spec, dx, dy, aim, slack=0.0):
    """slack widens the test for targets with bodies bigger than one cell."""
    if spec.shape in ('line', 'arrow'):
        along = dx * aim[0] + dy * aim[1]
        across = abs(dx * aim[1] - dy * aim[0])
        if spec.shape == 'line' and math.hypot(dx, dy) <= LINE_POINT_BLANK + slack:
            return True
        return -slack <= along <= spec.reach + slack and across <= spec.width + slack
    dist = math.hypot(dx, dy)
    if dist - slack > spec.reach:
        return False
    if spec.shape == 'circle' or dist < 1.0 + slack:
        return True
    cos = (dx * aim[0] + dy * aim[1]) / dist
    widen = math.degrees(math.atan2(slack, dist))
    return cos >= math.cos(math.radians(min(180.0, spec.half_angle + widen)))


def cell_center(x, y):
    return int(x) + 0.5, (int(y / ASPECT) + 0.5) * ASPECT


def turn_towards(facing, goal, max_turn):
    """Rotates unit vector `facing` towards `goal` by at most `max_turn` radians."""
    current = math.atan2(facing[1], facing[0])
    diff = (math.atan2(goal[1], goal[0]) - current + math.pi) % (2 * math.pi) - math.pi
    angle = current + max(-max_turn, min(max_turn, diff))
    return math.cos(angle), math.sin(angle)


def normalize(x, y):
    d = math.hypot(x, y)
    return (x / d, y / d) if d > 1e-9 else (0.0, 0.0)


class Player:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.hp = PLAYER_HP
        self.aim_cell = (1, 0)
        self.aim = (1.0, 0.0)
        self.meter = 0.0
        self.weapon = SWORD
        self.combo_stage = 0
        self.combo_timer = 0.0
        self.current = None
        self.strike = None
        self.repeats_left = 0
        self.repeat_timer = 0.0
        self.startup = 0.0
        self.busy = 0.0
        self.hurt_flash = 0.0
        self.invulnerable = 0.0

    def set_aim(self, cell_dir):
        self.aim_cell = cell_dir
        self.aim = normalize(*cell_dir)

    @property
    def aim_name(self):
        return DIRECTION_NAMES[self.aim_cell]


class Enemy:
    def __init__(self, x, y, rng, wave=1, kind=INFANTRY):
        level = min(wave, WAVE_SCALE_CAP) - 1
        self.kind = kind
        self.x, self.y = x, y
        self.hp = self.max_hp = round(kind.hp * (1 + WAVE_HP_GROWTH * level))
        self.alive = True
        self.state = 'chase'      # chase | windup | stagger
        self.speed = rng.uniform(*kind.speed) * (1 + WAVE_SPEED_GROWTH * level)
        self.cooldown = rng.uniform(0.5, 2.5)
        self.windup = 0.0
        self.stagger = 0.0
        self.kbx = self.kby = 0.0
        self.flash = 0.0
        self.corpse = 0.0
        self.target = None
        self.squad = None
        self.slot = None
        self.post = None
        self.engaged = False
        self.engaged_for = 0.0
        self.returning = False
        self.facing = (-1.0, 0.0)
        self.burn = 0.0
        self.burn_tick = 0.0
        self.chill = 0
        self.chill_time = 0.0
        self.frozen = 0.0
        self.poison = 0           # stacks
        self.poison_time = 0.0
        self.poison_tick = 0.0
        self.rooted = 0.0
        self.warlord = False
        self.traits = ()
        self.nemesis = None
        self.flee_at = []         # HP fractions still to cross at which this Commander considers running
        self.fleeing = None       # the side it is running for

    @property
    def tumbling(self):
        return math.hypot(self.kbx, self.kby) > 3.0

    def knock(self, direction, distance, stagger, armoured=True):
        """Returns False when armour absorbed the stagger."""
        distance *= self.kind.knockback_taken
        staggered = stagger > 0 and stagger >= (self.kind.stagger_threshold if armoured else 0.0)
        if not staggered:
            distance *= 0.5
        self.kbx = direction[0] * distance * KNOCKBACK_DECAY
        self.kby = direction[1] * distance * KNOCKBACK_DECAY
        if staggered:
            self.state = 'stagger'
            self.stagger = max(self.stagger, stagger)
        return staggered


@dataclass(eq=False)
class Room:
    gx: int
    gy: int
    name: str
    perk: str
    claimed: bool = False
    garrison: list = None     # surviving defenders while the player is elsewhere; None until first entered
    wave: int = 0
    left_at: float = 0.0
    defending: bool = False   # an assault arrived while the player was here
    captain: 'Enemy' = None   # allied captain posted here; persists, with its HP, while the chamber is yours
    traits: tuple = ()        # what the garrison's Commander and Veterans resist
    nemesis: 'Nemesis' = None


@dataclass(frozen=True)
class Mission:
    cols: int = 3
    rows: int = 3
    garrison: int = ENEMY_COUNT   # soldiers plus Commander in each chamber
    time_limit: float = 0.0       # seconds; 0 leaves the mission untimed
    allies: int = ALLY_RESERVE
    captains: int = CAPTAIN_RESERVE
    boons: bool = False           # offer a choice of boons at the start and after every claim
    veteran_scale: float = 1.0    # multiplies each garrison's starting Veterans
    warlord: bool = False         # the chamber farthest from the Camp is held by a Warlord
    layout: tuple = None          # ((pos, perk), ...) for every chamber; None draws a new one each run
    nemeses: tuple = ()           # Nemesis records, each given command of a chamber

    def __post_init__(self):
        if not (1 <= self.cols <= MAX_BOARD_SIDE and 1 <= self.rows <= MAX_BOARD_SIDE) or self.cols * self.rows < 2:
            raise ValueError(f'board must be between 1x2 and {MAX_BOARD_SIDE}x{MAX_BOARD_SIDE}')
        if self.garrison < len(SQUAD_ROLES) + 1:
            raise ValueError(f'garrison needs at least {len(SQUAD_ROLES) + 1} (one per squad plus the Commander)')
        if self.allies < 0 or self.captains < 0:
            raise ValueError('allies and captains cannot be negative')

    @property
    def home(self):
        return self.cols // 2, self.rows // 2

    @property
    def scale(self):
        """Garrison size relative to the original 30, used to size waves, Veterans and assaults."""
        return self.garrison / ENEMY_COUNT


CLASSIC = Mission(layout=CLASSIC_LAYOUT)


def room_name(pos, home, perk):
    if pos == home:
        return 'Camp'
    dx, dy = pos[0] - home[0], pos[1] - home[1]
    where = '-'.join(filter(None, ('North' if dy < 0 else 'South' if dy > 0 else '',
                                   'West' if dx < 0 else 'East' if dx > 0 else '')))
    far = 'Far ' if max(abs(dx), abs(dy)) > 1 else ''
    return f'{far}{where} {PERK_NOUNS[perk]}'


@dataclass(eq=False)
class Squad:
    role: str        # line | flank | guard | ring
    size: int
    side: int = 1    # which flank


@dataclass(eq=False)
class Assault:
    source: Room
    target: Room
    timer: float
    force: list = None    # set once it arrives and starts besieging the target's captain

    @property
    def besieging(self):
        return self.force is not None


@dataclass
class Effect:
    spec: AttackSpec
    x: float
    y: float
    aim: tuple
    sweep: int = 1
    t: float = 0.0


@dataclass(eq=False)
class Strike:
    """Results of one attack, gathered until all of its arrows have landed."""
    spec: AttackSpec
    pending: int = 0
    phase: int = 0
    hits: int = 0
    damage: int = 0
    meter: float = 0.0
    armored: bool = False
    killed: dict = field(default_factory=dict)
    backstabs: int = 0
    crits: int = 0
    shattered: int = 0
    shocked: set = field(default_factory=set)   # each foe sends out at most one arc per attack
    resisted: bool = False


@dataclass
class Arc:
    x1: float
    y1: float
    x2: float
    y2: float
    t: float = 0.0


@dataclass(eq=False)
class Projectile:
    strike: Strike
    x: float
    y: float
    dx: float
    dy: float
    travelled: float = 0.0
    struck: set = field(default_factory=set)


@dataclass
class Floater:
    text: str
    x: float
    y: float
    style: str
    duration: float = 0.8
    t: float = 0.0


@dataclass
class AttackResult:
    name: str
    hits: int
    kills: int
    damage: int


@dataclass
class Stats:
    defeated: int = 0
    hits: int = 0
    best_hits: int = 0
    rooms_claimed: int = 0
    rooms_lost: int = 0
    assaults_repelled: int = 0
    ally_kills: int = 0
    allies_lost: int = 0
    captains_lost: int = 0
    veterans: int = 0
    commanders: int = 0
    damage_dealt: int = 0
    damage_taken: int = 0
    attacks: int = 0
    musou_used: int = 0
    backstabs: int = 0
    crits: int = 0
    shatters: int = 0
    status_kills: int = 0
    escaped: int = 0
    nemeses_slain: int = 0
    resisted: int = 0


class Game:
    def __init__(self, width, height, seed=None, mission=None):
        self.rng = random.Random(seed)
        self.mission = mission or Mission()
        self.home = self.mission.home
        self.width, self.height = width, height
        self.player = Player(width / 2, height * ASPECT / 2)
        self.rooms = self._build_rooms()
        self.room = self.rooms[self.home]
        self.warlord_room = None
        if self.mission.warlord:
            hx, hy = self.home
            self.warlord_room = max((pos for pos in self.rooms if pos != self.home),
                                    key=lambda pos: (abs(pos[0] - hx) + abs(pos[1] - hy), pos))
        self.warlord_reserve = None   # the Warlord, waiting in an unvisited chamber it fell back to
        self.usage = {}               # damage dealt with each weapon, by name; a run carries it between missions
        self.escaped = []             # Nemesis records of Commanders that got away this mission
        self.slain = []               # Nemeses killed this mission
        if self.mission.nemeses:
            free = [pos for pos in self.rooms if pos not in (self.home, self.warlord_room)]
            for n, pos in zip(self.mission.nemeses, self.rng.sample(free, min(len(free), len(self.mission.nemeses)))):
                self.rooms[pos].nemesis = n
        self.room_wave = 0
        self.enemies = []
        self.allies = []
        self.support_timer = ALLY_FIRST
        self.assaults = []
        self.reserve = self.mission.allies
        self.captains_spare = self.mission.captains
        self.assault_timer = ASSAULT_FIRST * self.assault_tempo
        self.effects = []
        self.projectiles = []
        self.floaters = []
        self.log = deque(maxlen=5)
        self.stats = Stats()
        self.state = 'playing'
        self.boons = {}           # slot -> status Boon
        self.upgrades = set()     # keys of upgrade and duo boons held
        self.offer = []
        self.arcs = []
        self.end_delay = END_SCREEN_DELAY
        self.time = 0.0
        self.hitstop = 0.0
        self.flash = 0.0
        self.flash_total = 0.0
        self.flash_kind = None
        self.last_result = None
        self.move = (0, 0)
        self.buffered = None
        self.pending_weapon = None
        self.next_enemy_attack = 0.0
        self.next_engage = 0.0
        self._damage_log = None
        self.reinforce_timer = 0.0
        self.reinforce_points = []
        self.add_log(f'Camp secured. Claim all {len(self.rooms) - 1} chambers!', 'info')
        if self.mission.time_limit:
            minutes, seconds = divmod(int(self.mission.time_limit), 60)
            self.add_log(f'You have {minutes}:{seconds:02d}', 'hurt')
        self.add_log('Walk through a doorway to attack', 'dim')
        if self.mission.boons:
            self._offer_boons()

    def _build_rooms(self):
        m = self.mission
        chambers = [(gx, gy) for gy in range(m.rows) for gx in range(m.cols) if (gx, gy) != self.home]
        if m.layout is not None:
            perks = dict(m.layout)
        else:
            # Deal the pool out in shuffled rounds: small boards get a different subset each run,
            # and big boards only repeat a perk once every perk is on the board.
            drawn = []
            while len(drawn) < len(chambers):
                drawn.extend(self.rng.sample(PERK_POOL, len(PERK_POOL)))
            perks = dict(zip(chambers, drawn))
        perks[self.home] = 'camp'
        names = {pos: room_name(pos, self.home, perk) for pos, perk in perks.items()}
        seen = {}
        for pos in sorted(names, key=lambda p: (p[1], p[0])):
            n = seen[names[pos]] = seen.get(names[pos], 0) + 1
            if n > 1:
                names[pos] += f' {n}'
        return {pos: Room(*pos, names[pos], perks[pos], claimed=pos == self.home) for pos in perks}

    @property
    def time_left(self):
        return max(0.0, self.mission.time_limit - self.time) if self.mission.time_limit else None

    @property
    def assault_tempo(self):
        """Multiplier on assault timings, so short missions see the same number of attacks as long ones."""
        limit = self.mission.time_limit
        if not limit:
            return 1.0
        return min(1.0, max(ASSAULT_TEMPO_MIN, limit / ASSAULT_TEMPO_REFERENCE))

    @property
    def assault(self):
        """The assault most recently declared, if any."""
        return self.assaults[-1] if self.assaults else None

    @property
    def max_x(self):
        return self.width - 0.001

    @property
    def max_y(self):
        return self.height * ASPECT - 0.001

    def clamp(self, x, y):
        return min(max(x, 0.0), self.max_x), min(max(y, 0.0), self.max_y)

    def alive_enemies(self):
        return [e for e in self.enemies if e.alive]

    def resize(self, width, height):
        self.width, self.height = width, height
        p = self.player
        p.x, p.y = self.clamp(p.x, p.y)
        for e in self.enemies + self.allies:
            e.x, e.y = self.clamp(e.x, e.y)

    # ---------------------------------------------------------------- rooms

    @property
    def chambers_total(self):
        return len(self.rooms) - 1

    @property
    def held(self):
        return sum(r.claimed for r in self.rooms.values()) - 1

    def _level(self):
        return 1 + self.held + self.room_wave

    def doors(self):
        return [side for side, (dx, dy) in DOOR_DIRS.items()
                if (self.room.gx + dx, self.room.gy + dy) in self.rooms]

    def neighbours(self, room):
        found = (self.rooms.get((room.gx + dx, room.gy + dy)) for dx, dy in DOOR_DIRS.values())
        return [r for r in found if r]

    def _near(self, room, perk):
        return any(n.claimed and n.perk == perk for n in self.neighbours(room))

    def _perk_held(self, perk):
        return sum(r.claimed and r.perk == perk for r in self.rooms.values())

    def _side_towards(self, room, other):
        return next(s for s, (dx, dy) in DOOR_DIRS.items() if (room.gx + dx, room.gy + dy) == (other.gx, other.gy))

    def has_commander(self, room):
        if room is self.room:
            return self.commander() is not None
        if room.claimed:
            return False
        return room.garrison is None or any(e.alive and e.kind is COMMANDER for e in room.garrison)

    def door_cells(self, side):
        """First and last cell along the wall that the doorway on `side` covers."""
        if side in 'NS':
            mid, half = self.width // 2, DOOR_HALF_WIDTH
        else:
            mid, half = self.height // 2, DOOR_HALF_HEIGHT
        return mid - half, mid + half

    def neighbour(self, side):
        dx, dy = DOOR_DIRS[side]
        return self.rooms.get((self.room.gx + dx, self.room.gy + dy))

    def door_point(self, side, inset=1.0):
        """A point just inside the doorway on `side`."""
        lo, hi = self.door_cells(side)
        mid = (lo + hi + 1) / 2
        x = {'W': inset, 'E': self.max_x - inset}.get(side, mid)
        y = {'N': inset, 'S': self.max_y - inset}.get(side, mid * ASPECT)
        return x, y

    def enter_room(self, pos, via=None):
        """Move into the room at `pos`. `via` is the wall the player walked out through."""
        self._leave_room()
        room = self.rooms[pos]
        p = self.player
        if via:
            p.x, p.y = self.door_point(OPPOSITE[via])
        self.room = room
        self.room_wave = room.wave
        self.effects = []
        for arrow in list(self.projectiles):
            self._end_projectile(arrow)
        self.floaters = []
        self.arcs = []
        self.reinforce_points = []
        self.buffered = None
        self.allies = []
        self.support_timer = ALLY_FIRST
        siege = next((a for a in self.assaults if a.target is room and a.besieging), None)
        if siege:
            self.enemies = []
            self.assaults.remove(siege)
            self._post_captain(room)
            self._defend(room, siege.force)
        elif room.claimed:
            self.enemies = []
            self.add_log(f'Entered {room.name} (yours)', 'dim')
            if room.captain is None and (room.gx, room.gy) != self.home and self.captains_spare:
                self._assign_captain(room)
            else:
                self._post_captain(room)
        elif room.garrison is None:
            self.add_log(f'Storming {room.name}!', 'hurt')
            self.enemies = self._spawn_garrison()
            self.flash, self.flash_kind = 0.15, 'heavy'
        else:
            self.enemies = room.garrison
            away = self.time - room.left_at
            self._regroup(away)
            rejoined = self._refill(away)
            self.add_log(f'{room.name}: {len(self.enemies)} regroup', 'hurt')
            if rejoined:
                self.add_log(f'{rejoined} fresh soldiers rejoined', 'hurt')
            if any(e.warlord for e in self.enemies):
                self.add_log('The WARLORD holds this chamber!', 'hurt')

    def _leave_room(self):
        room = self.room
        for e in [e for e in self.enemies if e.alive and e.fleeing]:
            self._escape(e)
        for a in self.allies:
            if a.alive and a is not room.captain:
                self._return_ally(a)
        if room.claimed:
            return
        survivors = [e for e in self.enemies if e.alive]
        for e in survivors:
            e.state, e.target, e.engaged, e.returning = 'chase', None, False, False
            e.kbx = e.kby = e.flash = 0.0
        room.garrison = survivors
        room.wave = self.room_wave
        room.left_at = self.time
        if room.defending:
            room.defending = False
            self.stats.rooms_lost += 1
            self.add_log(f'{room.name} is lost!', 'hurt')
            if room.captain:
                self._return_ally(room.captain)
                room.captain = None
                self.add_log('Its captain withdraws', 'dim')
            if any(a.alive for a in self.allies):
                self.add_log('Allies fall back to the reserve', 'dim')

    def _regroup(self, away):
        """Defenders recover while the player is gone, and fall back from the doorway they come in by."""
        p = self.player
        for e in self.enemies:
            e.hp = min(e.max_hp, e.hp + round(e.max_hp * GARRISON_REGEN * away))
            e.cooldown = max(e.cooldown, 1.0)
            dx, dy = e.x - p.x, e.y - p.y
            if math.hypot(dx, dy) < ENTRY_CLEARANCE:
                ux, uy = normalize(dx, dy)
                if ux == uy == 0.0:
                    ux, uy = normalize(self.width / 2 - p.x, self.height * ASPECT / 2 - p.y)
                e.x, e.y = self.clamp(p.x + ux * ENTRY_CLEARANCE, p.y + uy * ENTRY_CLEARANCE)

    def _refill(self, away):
        """While its Commander lives, a garrison brings back fallen soldiers during the player's absence."""
        if not any(e.kind is COMMANDER for e in self.enemies):
            return 0
        count = min(self.mission.garrison - len(self.enemies), int(away / GARRISON_REFILL))
        remaining = count
        while remaining > 0:
            n = min(REINFORCE_GROUP, remaining)
            self.enemies.extend(self._raise_squad(*self._edge_point(), n, self._level(), *self._needed_role()))
            remaining -= n
        return count

    def _claim_room(self):
        room, p = self.room, self.player
        room.claimed = True
        room.garrison = None
        room.wave = 0
        self.stats.rooms_claimed += 1
        if room.defending:
            room.defending = False
            self.stats.assaults_repelled += 1
            self.add_log('ASSAULT REPELLED!', 'musou')
            banner = 'ASSAULT REPELLED!'
        else:
            self.add_log(f'{room.name} CLAIMED! ({self.held}/{self.chambers_total})', 'musou')
            self.add_log(f'Perk: {PERK_TEXT[room.perk]}', 'info')
            banner = 'CHAMBER CLAIMED!'
            if (room.gx, room.gy) != self.home and room.captain is None:
                if self.captains_spare:
                    self._assign_captain(room, at_player=True)
                else:
                    self.add_log('No captain to spare for it', 'hurt')
        self.floaters.append(Floater(banner, p.x, p.y - ASPECT * 2, 'musou', 2.0))
        self.flash, self.flash_kind = 0.4, 'musou_border'
        if all(r.claimed for r in self.rooms.values()):
            self.state = 'victory'
            self.add_log('Every chamber is yours!', 'musou')
        elif self.mission.boons and banner == 'CHAMBER CLAIMED!':
            self._offer_boons()

    # ---------------------------------------------------------------- boons

    def statuses(self):
        return {b.status for b in self.boons.values()}

    def has(self, key):
        return key in self.upgrades

    def _offer_boons(self):
        """Pause the mission for a choice of boons."""
        offer = draw_boons(self.rng, self.boons, self.upgrades)
        if offer:
            self.offer = offer
            self.state = 'boon'

    def replaces(self, boon):
        """The boon that taking `boon` would replace, if any."""
        return self.boons.get(boon.slot) if boon.slot else None

    def choose_boon(self, index):
        if self.state != 'boon' or not 0 <= index < len(self.offer):
            return
        boon = self.offer[index]
        if boon.slot:
            self.boons[boon.slot] = boon
        else:
            self.upgrades.add(boon.key)
        self.offer = []
        self.state = 'playing'
        self.add_log(f'Boon: {boon.name}', 'musou')

    def _spawn_garrison(self):
        """The room's soldiers plus its Commander, placed on the far side from the player."""
        rng, p = self.rng, self.player
        cx, cy = self.width / 2, self.height * ASPECT / 2
        level = self._level()
        if math.hypot(p.x - cx, p.y - cy) < 5:
            away, spread = rng.uniform(0, 2 * math.pi), 2 * math.pi
        else:
            away, spread = math.atan2(cy - p.y, cx - p.x), math.pi
        soldiers = self.mission.garrison - 1
        veteran_count = round((INITIAL_VETERANS + self.held) * self.mission.scale * self.mission.veteran_scale)
        veterans = set(rng.sample(range(soldiers), min(soldiers, veteran_count)))
        enemies = []
        groups = len(SQUAD_ROLES)
        for g, (role, side) in enumerate(SQUAD_ROLES):
            if spread >= 2 * math.pi:
                angle = away + (g - groups // 2) * spread / groups
            else:
                angle = away - spread / 2 + g * spread / (groups - 1)
            angle += rng.uniform(-0.2, 0.2)
            gx = cx + math.cos(angle) * self.width * 0.38
            gy = cy + math.sin(angle) * self.height * ASPECT * 0.38
            count = soldiers // groups + (1 if g < soldiers % groups else 0)
            squad = Squad(role, count, side)
            for _ in range(count):
                x, y = self.clamp(gx + rng.uniform(-3.5, 3.5), gy + rng.uniform(-3.5, 3.5))
                kind = VETERAN if len(enemies) in veterans else INFANTRY
                e = Enemy(x, y, rng, level, kind)
                e.squad = squad
                enemies.append(e)
        bx = cx + math.cos(away) * self.width * 0.25
        by = cy + math.sin(away) * self.height * ASPECT * 0.25
        commander = Enemy(*self.clamp(bx, by), rng, level, COMMANDER)
        room = self.room
        if (room.gx, room.gy) == self.warlord_room and self.warlord_reserve:
            commander, self.warlord_reserve = self.warlord_reserve, None
            commander.x, commander.y = self.clamp(bx, by)
            room.traits = commander.traits
        elif (room.gx, room.gy) == self.warlord_room:
            commander.warlord = True
            commander.hp = commander.max_hp = commander.max_hp * WARLORD_HP
            commander.flee_at = list(WARLORD_RETREATS)
            room.traits = counter_traits(self.usage, 1, rng)
        elif room.nemesis:
            n = room.nemesis
            n.traits = room.traits = counter_traits(self.usage, n.rank, rng)
            commander.nemesis = n
            commander.hp = commander.max_hp = round(commander.max_hp * (1 + NEMESIS_HP * n.rank))
            commander.flee_at = [FLEE_HP] if n.rank < NEMESIS_MAX_RANK else []
        else:
            commander.flee_at = [FLEE_HP]
            if TRAIT_CHANCE and rng.random() < TRAIT_CHANCE:
                room.traits = (rng.choice(TRAITS),)
        commander.traits = room.traits
        for e in enemies:
            if e.kind is VETERAN:
                e.traits = room.traits
        enemies.append(commander)
        if commander.warlord:
            self.add_log('The WARLORD holds this chamber!', 'hurt')
        if commander.nemesis:
            n = commander.nemesis
            self.add_log(f'{n.title} returns!', 'musou')
            self.add_log(f'Rank {n.rank}, fled from {n.origin}' if n.origin else f'Rank {n.rank} nemesis', 'hurt')
        if len(room.traits) == 1:
            self.add_log(f'{TRAIT_NAMES[room.traits[0]]}: {TRAIT_TEXT[room.traits[0]]}', 'title')
        elif room.traits:
            self.add_log('Resists ' + ', '.join(TRAIT_WEAPON[t] for t in room.traits), 'title')
        return enemies

    def commander(self):
        return next((e for e in self.enemies if e.alive and e.kind is COMMANDER), None)

    def _edge_point(self):
        p = self.player
        w, h = self.max_x, self.max_y
        best = None
        for _ in range(20):
            side = self.rng.randrange(4)
            t = self.rng.random()
            x, y = [(t * w, 1.0), (t * w, h - 1.0), (1.0, t * h), (w - 1.0, t * h)][side]
            d = math.hypot(x - p.x, y - p.y)
            if best is None or d > best[0]:
                best = (d, x, y)
            if d >= REINFORCE_MIN_DISTANCE:
                break
        return best[1], best[2]

    def _update_reinforcements(self, dt):
        """Reinforcements keep coming for as long as the room's Commander lives."""
        if self.room.claimed:
            return
        alive = len(self.alive_enemies())
        boss = self.commander()
        if not self.reinforce_points:
            if boss and alive <= round(REINFORCE_THRESHOLD * self.mission.scale):
                groups = math.ceil(self._wave_size(alive) / REINFORCE_GROUP)
                self.reinforce_points = [self._edge_point() for _ in range(groups)]
                self.reinforce_timer = REINFORCE_WARNING
                self.add_log(f'Wave {self.room_wave + 2}: reinforcements!', 'hurt')
            return
        if not boss:
            self.reinforce_points = []
            self.add_log('Reinforcements fall back!', 'kill')
            return
        self.reinforce_timer -= dt
        if self.reinforce_timer > 0:
            return
        self.room_wave += 1
        level = self._level()
        remaining = self._wave_size(alive)
        for i, (gx, gy) in enumerate(self.reinforce_points):
            count = math.ceil(remaining / (len(self.reinforce_points) - i))
            self.enemies.extend(self._raise_squad(gx, gy, count, level, *self._needed_role()))
            remaining -= count
        self.reinforce_points = []

    def _wave_size(self, alive):
        missing = self.mission.garrison - alive
        return math.ceil(missing / 2) if self._near(self.room, 'gate') else missing

    def _raise_squad(self, x, y, count, level, role, side=1, spread=3.0, traits=None):
        """Veterans share `traits`, by default those of the chamber the player is in."""
        traits = self.room.traits if traits is None else traits
        base, growth, cap = VETERAN_CHANCE
        veteran_chance = min(cap, base + growth * (level - 1))
        squad = Squad(role, count, side)
        members = []
        for _ in range(count):
            kind = VETERAN if self.rng.random() < veteran_chance else INFANTRY
            sx, sy = self.clamp(x + self.rng.uniform(-spread, spread), y + self.rng.uniform(-spread, spread))
            e = Enemy(sx, sy, self.rng, level, kind)
            e.squad = squad
            if kind is VETERAN:
                e.traits = traits
            members.append(e)
        return members

    def _needed_role(self):
        """Reinforcements rebuild the battle line first, then the flanks, then encircle the player."""
        squads = {e.squad for e in self.alive_enemies() if e.squad}
        lines = sum(sq.role == 'line' for sq in squads)
        flanks = [sq.side for sq in squads if sq.role == 'flank']
        if lines < 2:
            return 'line', 1
        if len(flanks) < 2:
            return 'flank', -flanks[0] if flanks else 1
        return 'ring', 1

    # ------------------------------------------------------------ territory

    def _update_support(self, dt):
        """Claimed chambers next door send squads of allies through their doorways."""
        if self.room.claimed:
            return
        sides = [s for s in self.doors() if self.neighbour(s).claimed]
        if not sides:
            return
        self.support_timer -= dt
        if self.support_timer > 0:
            return
        self.support_timer = ALLY_INTERVAL
        squad = ALLY_SQUAD + BARRACKS_SQUAD_BONUS * self._perk_held('barracks')
        room = squad * len(sides) - sum(a.alive and a.kind is ALLY for a in self.allies)
        arrived = 0
        for side in sides:
            count = min(squad, room - arrived, self.reserve)
            if count <= 0:
                break
            self.reserve -= count
            x, y = self.door_point(side, inset=1.5)
            for _ in range(count):
                ax, ay = self.clamp(x + self.rng.uniform(-2, 2), y + self.rng.uniform(-2, 2))
                ally = Enemy(ax, ay, self.rng, kind=ALLY)
                ally.cooldown = self.rng.uniform(0.2, 0.8)
                self.allies.append(ally)
            arrived += count
        if arrived:
            self.add_log(f'Allies arrive (+{arrived})', 'kill')

    def _update_assault(self, dt):
        """Hostile chambers with a living Commander strike back at claimed chambers next door."""
        for a in list(self.assaults):
            if a.besieging:
                captain = a.target.captain
                captain.hp -= CAPTAIN_SIEGE_DAMAGE * len(a.force) * dt
                if captain.hp <= 0:
                    captain.alive = False
                    self._lose_captain(a.target)
                    self.assaults.remove(a)
                    self._overrun(a.target, a.force)
                continue
            if not self.has_commander(a.source) or not a.target.claimed:
                self.add_log(f'{a.source.name} stands down', 'kill')
                self.assaults.remove(a)
                continue
            a.timer -= dt
            if a.timer <= 0:
                self._launch_assault(a)
        if self.held and len(self.assaults) < MAX_ASSAULTS:
            self.assault_timer -= dt
            if self.assault_timer <= 0:
                self._declare_assault()

    def _declare_assault(self):
        self.assault_timer = self.rng.uniform(*ASSAULT_INTERVAL) * self.assault_tempo
        targeted = {a.target for a in self.assaults}
        marching = {a.source for a in self.assaults}
        candidates = []
        for target in self.rooms.values():
            if (not target.claimed or (target.gx, target.gy) == self.home or self._near(target, 'fort')
                    or target in targeted):
                continue
            for source in self.neighbours(target):
                if (not source.claimed and source is not self.room and source not in marching
                        and self.has_commander(source)):
                    candidates.append((source, target))
        if not candidates:
            self.assault_timer = ASSAULT_RETRY
            return
        source, target = self.rng.choice(candidates)
        warning = max(ASSAULT_WARNING_MIN, ASSAULT_WARNING * self.assault_tempo)
        warning += TOWER_WARNING_BONUS if self._perk_held('tower') else 0.0
        self.assaults.append(Assault(source, target, warning))
        self.add_log(f'ATTACK on {target.name}!', 'hurt')
        self.add_log(f'from {source.name}: {warning:.0f}s', 'hurt')

    def _launch_assault(self, a):
        """The force arrives: you fight it at once if you are there, otherwise it besieges the chamber."""
        target = a.target
        x, y = self.door_point(self._side_towards(target, a.source), inset=3.0)
        size = max(3, round(ASSAULT_SIZE * self.mission.scale))
        level, third = self._level(), size // 3
        traits = a.source.traits
        force = (self._raise_squad(x, y, size - 2 * third, level, 'line', spread=5.0, traits=traits)
                 + self._raise_squad(x, y, third, level, 'flank', -1, spread=5.0, traits=traits)
                 + self._raise_squad(x, y, third, level, 'flank', 1, spread=5.0, traits=traits))
        if target is self.room:
            self.assaults.remove(a)
            self._defend(target, force)
            return
        if target.captain:
            a.force = force
            self.add_log(f'{target.name} BESIEGED!', 'hurt')
            self.add_log('Its captain holds the line', 'hurt')
        else:
            self.assaults.remove(a)
            self._overrun(target, force)

    def _defend(self, room, force):
        room.claimed = False
        room.traits = next((e.traits for e in force if e.traits), ())
        room.defending = True
        self.enemies.extend(force)
        self.support_timer = ALLY_FIRST
        self.add_log(f'{room.name}: HOLD IT!', 'hurt')
        self.flash, self.flash_kind = 0.3, 'heavy'

    def _assign_captain(self, room, at_player=False):
        self.captains_spare -= 1
        p = self.player
        room.captain = Enemy(*self.clamp(p.x + 2, p.y), self.rng, kind=CAPTAIN)
        self._post_captain(room, at_player)
        self.add_log(f'A captain takes command ({self.captains_spare} spare)', 'kill')

    def _post_captain(self, room, at_player=False):
        c = room.captain
        if not (c and c.alive):
            return
        c.state, c.target, c.windup, c.flash = 'chase', None, 0.0, 0.0
        c.kbx = c.kby = 0.0
        c.cooldown = max(c.cooldown, 0.5)
        if not at_player:
            c.x, c.y = self.width / 2, self.height * ASPECT / 2
        if c not in self.allies:
            self.allies.append(c)

    def _lose_captain(self, room):
        if room.captain:
            room.captain = None
            self.stats.captains_lost += 1
            self.add_log(f'Captain lost: {room.name}', 'hurt')

    def _return_ally(self, ally):
        if ally.kind is CAPTAIN:
            self.captains_spare += 1
        else:
            self.reserve += 1

    def _overrun(self, target, force):
        target.claimed = False
        target.traits = next((e.traits for e in force if e.traits), ())
        target.garrison = force
        target.wave = 0
        target.left_at = self.time
        self.stats.rooms_lost += 1
        self.add_log(f'{target.name} has fallen!', 'hurt')

    # ------------------------------------------------------------------ log

    def add_log(self, text, style='info'):
        self.log.append((text, style))
        self._damage_log = None

    def _log_damage(self, amount):
        if self._damage_log and self.time - self._damage_log[0] < 1.5 and self.log:
            _, total, count = self._damage_log
            total, count = total + amount, count + 1
            self.log[-1] = (f'Took {total} dmg ({count} hits)', 'hurt')
            self._damage_log = (self.time, total, count)
        else:
            self.log.append((f'Took {amount} dmg', 'hurt'))
            self._damage_log = (self.time, amount, 1)

    # --------------------------------------------------------------- input

    def set_move(self, vec):
        self.move = vec

    def set_aim(self, cell_dir):
        self.player.set_aim(cell_dir)

    def select_weapon(self, index):
        if self.state != 'playing' or not 0 <= index < len(WEAPONS):
            return
        if WEAPONS[index] is self.player.weapon:
            self.pending_weapon = None
            return
        self.pending_weapon = WEAPONS[index]
        self._try_switch()

    def _try_switch(self):
        p = self.player
        if not self.pending_weapon or p.busy > 0:
            return
        p.weapon, self.pending_weapon = self.pending_weapon, None
        p.combo_stage, p.combo_timer = 0, 0.0
        self.buffered = None
        self.add_log(f'Switched to {p.weapon.name}', 'info')

    def request_attack(self, kind):
        if self.state != 'playing':
            return
        if kind == 'musou' and self.player.meter < 100:
            self.add_log(f'Musou not ready ({int(self.player.meter)}%)', 'dim')
            return
        self.buffered = (kind, ATTACK_BUFFER)
        self._try_buffered()

    def _try_buffered(self):
        p = self.player
        if not self.buffered or p.busy > 0:
            return
        kind, _ = self.buffered
        self.buffered = None
        weapon = p.weapon
        if kind == 'light':
            continuing = 0 < p.combo_stage < len(weapon.lights) and p.combo_timer > 0
            stage = p.combo_stage if continuing else 0
            spec = weapon.lights[stage]
            p.combo_stage, p.combo_timer = stage + 1, spec.startup + spec.recovery + COMBO_WINDOW
        elif kind == 'heavy':
            spec = self.next_finisher()
            p.combo_stage, p.combo_timer = 0, 0.0
        else:
            if p.meter < 100:
                return
            spec = weapon.musou
            p.combo_stage, p.combo_timer = 0, 0.0
            p.meter = 0.0
            p.invulnerable = max(p.invulnerable, duration(spec) + spec.effect_time)
        self._start_attack(spec)

    def next_finisher(self):
        p = self.player
        stage = p.combo_stage if p.combo_timer > 0 else 0
        return p.weapon.finishers[min(stage, len(p.weapon.finishers) - 1)]

    def _start_attack(self, spec):
        p = self.player
        p.current = spec
        p.startup = spec.startup
        p.busy = duration(spec)
        p.strike = Strike(spec, pending=phases(spec))
        p.repeats_left = phases(spec)
        p.repeat_timer = 0.0
        if spec.startup <= 0:
            self._strike(spec)

    # --------------------------------------------------------------- combat

    def _strike(self, attack):
        """One hit of the current attack (multi-hit attacks call this repeatedly)."""
        p = self.player
        strike = p.strike
        spec = attack.finale if attack.finale and strike.phase == attack.repeat else attack
        strike.phase += 1
        p.repeats_left -= 1
        p.repeat_timer = attack.interval
        base = p.aim
        if spec.blink:
            target = self._ambush_target(spec.blink)
            if target:
                gap = target.kind.radius + 1.5
                p.x, p.y = self.clamp(target.x - target.facing[0] * gap, target.y - target.facing[1] * gap)
                base = target.facing
        # Lines start from the player's cell centre so a horizontal thrust stays on one row.
        # A dashing line hits everything along the path from where the dash started.
        ox, oy = cell_center(p.x, p.y) if spec.shape == 'line' else (p.x, p.y)
        if spec.dash:
            p.x, p.y = self.clamp(p.x + p.aim[0] * spec.dash, p.y + p.aim[1] * spec.dash)
            if spec.shape != 'line':
                ox, oy = p.x, p.y
        if spec.kind == 'heavy':
            self.flash, self.flash_kind = 0.12, 'heavy'
        elif spec.kind == 'musou' and strike.phase == 1:
            self.flash = self.flash_total = duration(attack) - attack.startup
            self.flash_kind = 'musou'
        if spec.shape == 'arrow':
            self._fire(strike)
            self._phase_done(strike)
            return

        aims = [rotate(base, 360 * i / spec.rays + spec.spin * (strike.phase - 1)) for i in range(spec.rays)]
        centres = [(ox + a[0] * spec.offset, oy + a[1] * spec.offset) for a in aims]
        for e in self.enemies:
            if not e.alive:
                continue
            ex, ey = cell_center(e.x, e.y)
            slack = e.kind.radius - INFANTRY.radius
            found = next(((a, ex - cx, ey - cy) for a, (cx, cy) in zip(aims, centres)
                          if in_area(spec, ex - cx, ey - cy, a, slack)), None)
            if found is None:
                continue
            aim, dx, dy = found
            radial = normalize(dx, dy) if math.hypot(dx, dy) > 0.1 else aim
            if spec.shape == 'arc':
                direction = normalize(radial[0] + aim[0] * 0.8, radial[1] + aim[1] * 0.8)
            elif spec.shape == 'line':
                direction = aim
            else:
                direction = radial
            self._hit(strike, e, direction, spec)

        stage = p.combo_stage if spec.kind == 'light' else strike.phase
        for aim, (cx, cy) in zip(aims, centres):
            self.effects.append(Effect(spec, cx, cy, aim, -1 if stage % 2 == 0 else 1))
        self._phase_done(strike)

    def _phase_done(self, strike):
        strike.pending -= 1
        if strike.pending == 0:
            self._resolve(strike)

    def _fire(self, strike):
        p, spec = self.player, strike.spec
        x, y = cell_center(p.x, p.y)
        base = math.atan2(p.aim[1], p.aim[0]) + math.radians(spec.spin * (strike.phase - 1))
        if spec.spread >= 360:
            angles = [base + 2 * math.pi * i / spec.arrows for i in range(spec.arrows)]
        elif spec.arrows > 1:
            angles = [base + math.radians(spec.spread) * (2 * i / (spec.arrows - 1) - 1) for i in range(spec.arrows)]
        else:
            angles = [base]
        strike.pending += len(angles)
        for a in angles:
            self.projectiles.append(Projectile(strike, x, y, math.cos(a), math.sin(a)))

    def _ambush_target(self, reach):
        p = self.player
        best = None
        for e in self.alive_enemies():
            dx, dy = e.x - p.x, e.y - p.y
            dist = math.hypot(dx, dy)
            if 0 < dist <= reach and (dx * p.aim[0] + dy * p.aim[1]) / dist >= 0.5:
                if best is None or dist < best[0]:
                    best = (dist, e)
        return best and best[1]

    @staticmethod
    def _from_behind(e, direction):
        """`direction` is the way the blow travels; it lands in the back if that is the way the target faces."""
        return e.facing[0] * direction[0] + e.facing[1] * direction[1] > BACKSTAB_COS

    def _slot_status(self, spec):
        """The status this move applies, if any, and how strong a dose."""
        if spec.kind == 'heavy':
            boon = self.boons.get('finisher') if spec in STRONG_FINISHERS else None
            return (boon.status, FINISHER_POTENCY) if boon else (None, 0)
        boon = self.boons.get({'light': 'light', 'musou': 'musou'}.get(spec.kind))
        return (boon.status, 1) if boon else (None, 0)

    @property
    def crit_chance(self):
        return CRIT_CHANCE + (KEEN_EYE_CHANCE if self.has('keen-eye') else 0.0)

    def _hit(self, strike, e, direction, spec=None):
        spec, s, p = spec or strike.spec, self.stats, self.player
        damage = spec.damage
        backstab = False
        blow = direction if spec.shape == 'arrow' else normalize(e.x - p.x, e.y - p.y)
        if spec in BACKSTABBERS and 'watchful' not in e.traits:
            backstab = self._from_behind(e, blow)
        if backstab:
            damage *= BACKSTAB_DAMAGE
            strike.backstabs += 1
            s.backstabs += 1
        shattered = spec.kind in ('heavy', 'musou') and e.chill > 0
        if shattered:
            damage += spec.damage * SHATTER_BONUS * e.chill
            e.chill, e.chill_time, e.frozen = 0, 0.0, 0.0
            strike.shattered += 1
            s.shatters += 1
        if e.kind is COMMANDER and self._near(self.room, 'keep'):
            damage *= KEEP_COMMANDER_DAMAGE
        if e.rooted > 0:
            damage *= DEEP_ROOTS_BONUS if self.has('deep-roots') else ROOT_BONUS
        weapon = SPEC_WEAPON.get(spec)
        resisted = weapon is not None and self._resists(e, WEAKNESS[weapon.name], blow)
        if resisted:
            damage *= RESIST_DAMAGE
            strike.resisted = True
            s.resisted += 1
        chance = self.crit_chance
        if chance > 0 and self.rng.random() < chance:
            damage *= CRIT_DAMAGE
            strike.crits += 1
            s.crits += 1
        damage = round(damage)
        dealt = min(damage, e.hp)
        if weapon:
            self.usage[weapon.name] = self.usage.get(weapon.name, 0) + dealt
        strike.damage += dealt
        strike.hits += 1
        s.damage_dealt += dealt
        s.hits += 1
        e.hp -= damage
        armoured = not (e.kind is VETERAN and self._near(self.room, 'armory')) and not (backstab and e.kind is not COMMANDER)
        knockback, stagger = spec.knockback * self.rng.uniform(0.85, 1.15), spec.stagger
        if resisted:
            knockback, stagger = knockback * 0.5, 0.0
        if not e.knock(direction, knockback, stagger, armoured) and not resisted:
            strike.armored = True
        e.flash = 0.15
        strike.meter += spec.meter_per_hit
        if strike.hits == 1:
            self.hitstop = max(self.hitstop, spec.hitstop)
        status, potency = self._slot_status(spec)
        if e.hp <= 0:
            e.alive = False
            e.corpse = CORPSE_TIME
            strike.killed[e.kind.name] = strike.killed.get(e.kind.name, 0) + 1
            strike.meter += e.kind.meter_on_kill
            s.defeated += 1
            s.veterans += e.kind is VETERAN
            s.commanders += e.kind is COMMANDER
            if e.nemesis:
                self._avenge(e.nemesis)
            if e.burn > 0:
                self._spread_burn(e)
        elif status == 'burn':
            e.burn = max(e.burn, self._burn_time() * potency)
        elif status == 'chill':
            for _ in range(potency):
                self._apply_chill(e)
        elif status == 'poison':
            self._apply_poison(e, potency)
        elif status == 'nature':
            e.rooted = max(e.rooted, (DEEP_ROOTS_TIME if self.has('deep-roots') else ROOT_TIME) * potency)
        if status == 'shock':
            self._shock_from(e, strike, potency)
        elif shattered and self.has('thunderfrost'):
            self._shock_from(e, strike)

    def _resists(self, e, trait, blow):
        """A shield only turns arrows that strike it from the front."""
        if trait not in e.traits:
            return False
        return trait != 'shielded' or e.facing[0] * blow[0] + e.facing[1] * blow[1] < 0

    # --------------------------------------------------------------- nemeses

    def _avenge(self, n):
        p = self.player
        self.slain.append(n)
        self.stats.nemeses_slain += 1
        p.meter = 100.0
        self.add_log(f'{n.title} is slain!', 'musou')
        self.floaters.append(Floater('NEMESIS SLAIN!', p.x, p.y - ASPECT * 3.5, 'musou', 2.0))

    def _consider_flight(self, e):
        """Called as the Commander's HP crosses a threshold in `flee_at`; it may make for a doorway."""
        while e.flee_at and e.hp <= e.max_hp * e.flee_at[0]:
            e.flee_at.pop(0)
        if e.fleeing:
            return
        doors = self.doors()
        if e.warlord:
            sides = [s for s in doors if not self.neighbour(s).claimed]
        else:
            if self.rng.random() >= (NEMESIS_FLEE_CHANCE if e.nemesis else FLEE_CHANCE):
                return
            sides = [s for s in doors if not self.neighbour(s).claimed] or doors
        if not sides:
            return
        p = self.player
        e.fleeing = max(sides, key=lambda s: math.hypot(self.door_point(s)[0] - p.x, self.door_point(s)[1] - p.y))
        e.state, e.windup, e.engaged = 'chase', 0.0, True
        e.walk_speed, e.speed = e.speed, FLEE_SPEED
        who = 'The WARLORD' if e.warlord else e.nemesis.title if e.nemesis else 'The Commander'
        self.add_log(f'{who} flees {SIDE_NAMES[e.fleeing]}!', 'hurt')
        self.add_log('Cut it down before it escapes', 'info')
        self.floaters.append(Floater('FLEEING!', e.x, e.y - ASPECT * 1.5, 'title', 1.5))

    def _escape(self, e):
        """The fleeing Commander reaches its doorway: the Warlord falls back next door, anyone else is gone."""
        side, e.fleeing = e.fleeing, None
        dest = self.neighbour(side)
        e.alive = False
        e.corpse = 0.0
        e.kbx = e.kby = 0.0
        self.stats.escaped += 1
        self.enemies = [o for o in self.enemies if o is not e]
        if e.warlord:
            e.alive = True
            e.speed = e.walk_speed
            e.state, e.target, e.engaged, e.post, e.windup = 'chase', None, False, None, 0.0
            self.warlord_room = (dest.gx, dest.gy)
            if dest.garrison is None:
                self.warlord_reserve = e
            else:
                e.x, e.y = self.width / 2, self.height * ASPECT / 2
                dest.garrison = [o for o in dest.garrison if o.kind is not COMMANDER] + [e]
                dest.traits = e.traits
            self.add_log(f'The WARLORD falls back to {dest.name}!', 'hurt')
            return
        n = e.nemesis
        if n:
            n.rank = min(NEMESIS_MAX_RANK, n.rank + 1)
        else:
            n = Nemesis(self._nemesis_name())
        n.origin = self.room.name
        self.escaped.append(n)
        self.add_log(f'{n.name} escapes! It will be back', 'hurt')
        p = self.player
        self.floaters.append(Floater('ESCAPED!', p.x, p.y - ASPECT * 3, 'hurt', 1.8))

    def _nemesis_name(self):
        taken = {n.name for n in self.mission.nemeses + tuple(self.escaped)}
        return self.rng.choice([name for name in NEMESIS_NAMES if name not in taken] or NEMESIS_NAMES)

    # -------------------------------------------------------------- statuses

    def _burn_time(self):
        return WILDFIRE_TIME if self.has('wildfire') else BURN_TIME

    def _spread_burn(self, source):
        radius = WILDFIRE_SPREAD if self.has('wildfire') else BURN_SPREAD
        plague = self.has('plague') and source.poison
        for o in self.alive_enemies():
            if o is not source and math.hypot(o.x - source.x, o.y - source.y) <= radius:
                o.burn = max(o.burn, self._burn_time())
                if plague:
                    o.poison = max(o.poison, source.poison)
                    o.poison_time = POISON_TIME

    def _apply_poison(self, e, stacks=1):
        e.poison = min(e.poison + stacks, VIRULENCE_MAX if self.has('virulence') else POISON_MAX)
        e.poison_time = POISON_TIME

    def _apply_chill(self, e):
        freeze_at = DEEP_FREEZE_MAX if self.has('deep-freeze') else CHILL_MAX
        cap = freeze_at - 1 if e.kind is COMMANDER else freeze_at
        e.chill = min(e.chill + 1, cap)
        e.chill_time = CHILL_TIME
        if e.chill >= freeze_at:
            e.frozen = DEEP_FREEZE_TIME if self.has('deep-freeze') else FREEZE_TIME
            e.state = 'stagger'
            e.stagger = max(e.stagger, e.frozen)

    def _shock_from(self, source, strike, potency=1):
        if source in strike.shocked:
            return
        strike.shocked.add(source)
        conductor = self.has('conductor')
        reach = CONDUCTOR_RANGE if conductor else SHOCK_RANGE
        jumps = (CONDUCTOR_JUMPS if conductor else SHOCK_JUMPS) * potency
        near = sorted((math.hypot(o.x - source.x, o.y - source.y), i, o) for i, o in enumerate(self.alive_enemies())
                      if o is not source)
        for dist, _, o in near[:jumps]:
            if dist > reach:
                break
            self.arcs.append(Arc(source.x, source.y, o.x, o.y))
            burning = o.burn > 0
            o.knock(normalize(o.x - source.x, o.y - source.y), 0.0, 0.3)
            self._status_damage(o, SHOCK_DAMAGE)
            if burning and self.has('overload'):
                o.burn = 0.0
                self.effects.append(Effect(OVERLOAD_FX, o.x, o.y, (1.0, 0.0)))
                for n in self.alive_enemies():
                    if math.hypot(n.x - o.x, n.y - o.y) <= OVERLOAD_RADIUS:
                        self._status_damage(n, OVERLOAD_DAMAGE)

    def _status_damage(self, e, amount):
        if not e.alive:
            return
        self.stats.damage_dealt += min(amount, e.hp)
        e.hp -= amount
        e.flash = max(e.flash, 0.1)
        if e.hp <= 0:
            s, p = self.stats, self.player
            e.alive = False
            e.corpse = CORPSE_TIME
            s.defeated += 1
            s.status_kills += 1
            s.veterans += e.kind is VETERAN
            s.commanders += e.kind is COMMANDER
            p.meter = min(100.0, p.meter + e.kind.meter_on_kill)
            if e.kind is COMMANDER:
                self.add_log('COMMANDER DEFEATED!', 'musou')
                self.floaters.append(Floater('COMMANDER DOWN!', p.x, p.y - ASPECT * 3, 'musou', 1.8))
            if e.nemesis:
                self._avenge(e.nemesis)
            if e.burn > 0:
                self._spread_burn(e)

    def _tick_status(self, e, dt):
        if e.burn > 0:
            e.burn -= dt
            e.burn_tick += dt
            while e.burn_tick >= BURN_TICK and e.alive:
                e.burn_tick -= BURN_TICK
                self._status_damage(e, BURN_TICK_DAMAGE)
            if e.burn <= 0:
                e.burn = e.burn_tick = 0.0
        if e.chill:
            e.chill_time -= dt
            if e.chill_time <= 0:
                e.chill = 0
        e.frozen = max(0.0, e.frozen - dt)
        if e.poison:
            # Blight checks the root before it wears off this frame.
            interval = POISON_TICK / 2 if self.has('blight') and e.rooted > 0 else POISON_TICK
            e.poison_tick += dt
            while e.poison_tick >= interval and e.alive:
                e.poison_tick -= interval
                self._status_damage(e, POISON_TICK_DAMAGE * e.poison)
            e.poison_time -= dt
            if e.poison_time <= 0:
                e.poison, e.poison_time, e.poison_tick = 0, 0.0, 0.0
        e.rooted = max(0.0, e.rooted - dt)

    def _resolve(self, strike):
        p, spec = self.player, strike.spec
        hits, damage, killed = strike.hits, strike.damage, strike.killed
        kills = sum(killed.values())
        was_full = p.meter >= 100
        if spec.kind != 'musou' or killed.get('commander'):
            p.meter = min(100.0, p.meter + strike.meter)
        s = self.stats
        s.attacks += 1
        s.best_hits = max(s.best_hits, hits)
        if spec.kind == 'musou':
            s.musou_used += 1
        self.last_result = AttackResult(spec.name, hits, kills, damage)

        style = spec.kind
        armored = strike.armored
        if hits:
            self.add_log(f'{spec.name}: {hits} hit, {damage} dmg', style)
            label = f'{hits} HIT' + ('S' if hits > 1 else '') + ('!' if hits >= 5 else '')
            if spec.kind == 'musou':
                label = f'MUSOU x{hits}!'
            self.floaters.append(Floater(label, p.x, p.y - ASPECT * 1.5, style))
        else:
            self.add_log(f'{spec.name}: miss', 'dim')
        if armored:
            self.floaters.append(Floater('ARMOR', p.x, p.y + ASPECT * 2.5, 'dim', 0.5))
        if strike.resisted:
            self.floaters.append(Floater('RESISTED', p.x, p.y + ASPECT * 3, 'dim', 0.7))
        if strike.backstabs:
            self.floaters.append(Floater('BACKSTAB!', p.x, p.y - ASPECT * 2.5, 'heavy', 1.0))
        elif strike.crits:
            self.floaters.append(Floater('CRIT!', p.x, p.y - ASPECT * 2.5, 'title', 0.8))
        if strike.shattered:
            self.floaters.append(Floater('SHATTER!', p.x, p.y + ASPECT * 2.5, 'musou', 1.0))
        if kills:
            parts = [f'{n} {name}' + ('s' if n > 1 and name != 'infantry' else '')
                     for name, n in killed.items() if name != 'commander']
            if parts:
                self.add_log('Defeated ' + ', '.join(parts), 'kill')
            self.floaters.append(Floater(f'KO x{kills}', p.x, p.y + ASPECT * 1.5, 'kill', 1.0))
        if killed.get('commander'):
            self.add_log('COMMANDER DEFEATED!', 'musou')
            self.add_log('No more reinforcements. Clear the room!', 'info')
            self.floaters.append(Floater('COMMANDER DOWN!', p.x, p.y - ASPECT * 3, 'musou', 1.8))
            self.flash, self.flash_kind = 0.3, 'heavy'
        if not was_full and p.meter >= 100:
            self.add_log('Musou meter FULL - press M!', 'musou')

    def _hurt_player(self, amount):
        p = self.player
        if p.invulnerable > 0 or self.state != 'playing':
            return
        amount = min(amount, p.hp)
        p.hp -= amount
        p.hurt_flash = 0.15
        self.stats.damage_taken += amount
        self._log_damage(amount)
        if p.hp <= 0:
            self.state = 'gameover'
            self.add_log('You have fallen...', 'hurt')

    def _hurt_ally(self, ally, amount):
        ally.hp -= amount
        ally.flash = 0.15
        if ally.hp <= 0:
            ally.alive = False
            ally.corpse = CORPSE_TIME
            if ally.kind is CAPTAIN:
                self._lose_captain(self.room)
            else:
                self.stats.allies_lost += 1

    def _ally_hit(self, ally, e):
        e.hp -= ally.kind.damage
        e.flash = 0.15
        knockback, stagger = (CAPTAIN_KNOCKBACK, CAPTAIN_STAGGER) if ally.kind is CAPTAIN else (ALLY_KNOCKBACK,
                                                                                               ALLY_STAGGER)
        e.knock(normalize(e.x - ally.x, e.y - ally.y), knockback, stagger)
        if e.hp <= 0:
            e.alive = False
            e.corpse = CORPSE_TIME
            self.stats.ally_kills += 1

    # --------------------------------------------------------------- update

    def update(self, dt):
        self._update_effects(dt)
        if self.state == 'boon':
            return
        if self.state != 'playing':
            self._update_knockback_only(dt)
            return
        self.time += dt
        if self.mission.time_limit and self.time >= self.mission.time_limit:
            self.state = 'timeout'
            self.add_log("Time's up!", 'hurt')
            return
        self._update_player(dt)
        self._update_projectiles(dt)
        if self.hitstop > 0:
            self.hitstop -= dt
        else:
            self._update_enemies(dt)
            self._update_allies(dt)
        self._update_support(dt)
        self._update_reinforcements(dt)
        self._update_assault(dt)
        self.enemies = [e for e in self.enemies if e.alive or e.corpse > 0 or e.kbx or e.kby]
        self.allies = [a for a in self.allies if a.alive or a.corpse > 0]
        if not self.room.claimed and not self.alive_enemies() and not self.reinforce_points \
                and not self.projectiles:
            self._claim_room()

    def _update_effects(self, dt):
        if self.state not in ('playing', 'boon'):
            self.end_delay = max(0.0, self.end_delay - dt)
        self.flash = max(0.0, self.flash - dt)
        for e in self.effects:
            e.t += dt
        self.effects = [e for e in self.effects if e.t < e.spec.effect_time]
        for f in self.floaters:
            f.t += dt
        self.floaters = [f for f in self.floaters if f.t < f.duration]
        for a in self.arcs:
            a.t += dt
        self.arcs = [a for a in self.arcs if a.t < ARC_TIME]

    def _update_player(self, dt):
        p = self.player
        p.hurt_flash = max(0.0, p.hurt_flash - dt)
        p.invulnerable = max(0.0, p.invulnerable - dt)
        p.combo_timer = max(0.0, p.combo_timer - dt)
        if p.combo_timer <= 0:
            p.combo_stage = 0

        if p.current and p.startup > 0:
            p.startup -= dt
            if p.startup <= 0:
                self._strike(p.current)
        elif p.current and p.repeats_left > 0:
            p.repeat_timer -= dt
            if p.repeat_timer <= 0:
                self._strike(p.current)
        if p.busy > 0:
            p.busy -= dt
            if p.busy <= 0:
                p.current = None
        self._try_switch()

        if self.buffered:
            kind, remaining = self.buffered
            remaining -= dt
            self.buffered = (kind, remaining) if remaining > 0 else None
            self._try_buffered()

        mx, my = normalize(*self.move)
        factor = p.current.move_factor if p.current else 1.0
        nx = p.x + mx * PLAYER_SPEED * factor * dt
        ny = p.y + my * PLAYER_SPEED * factor * dt
        side = 'W' if nx < 0 else 'E' if nx > self.max_x else 'N' if ny < 0 else 'S' if ny > self.max_y else None
        if side and side in self.doors():
            lo, hi = self.door_cells(side)
            along = int(p.x) if side in 'NS' else int(p.y / ASPECT)
            if lo <= along <= hi:
                room = self.neighbour(side)
                self.enter_room((room.gx, room.gy), via=side)
                return
        p.x, p.y = self.clamp(nx, ny)

    def _update_projectiles(self, dt):
        for arrow in list(self.projectiles):
            spec = arrow.strike.spec
            steps = max(1, math.ceil(ARROW_SPEED * dt / ARROW_STEP))
            step = ARROW_SPEED * dt / steps
            for _ in range(steps):
                arrow.x += arrow.dx * step
                arrow.y += arrow.dy * step
                arrow.travelled += step
                if arrow.travelled > spec.reach or not (0 <= arrow.x < self.width and 0 <= arrow.y < self.max_y + ASPECT):
                    self._end_projectile(arrow)
                    break
                target = self._arrow_target(arrow)
                if target:
                    arrow.struck.add(target)
                    self._hit(arrow.strike, target, (arrow.dx, arrow.dy))
                    if not spec.pierce:
                        self._end_projectile(arrow)
                        break

    def _arrow_target(self, arrow):
        for e in self.enemies:
            if not e.alive or e in arrow.struck:
                continue
            slack = e.kind.radius - INFANTRY.radius + arrow.strike.spec.width - 0.5
            ex, ey = cell_center(e.x, e.y)
            if abs(arrow.x - ex) <= 0.55 + slack and abs(arrow.y - ey) <= ASPECT / 2 + 0.05 + slack:
                return e
        return None

    def _end_projectile(self, arrow):
        self.projectiles.remove(arrow)
        self._phase_done(arrow.strike)

    def _apply_knockback(self, e, dt):
        if not (e.kbx or e.kby):
            return
        nx, ny = e.x + e.kbx * dt, e.y + e.kby * dt
        cx, cy = self.clamp(nx, ny)
        if cx != nx:
            e.kbx *= -0.3
        if cy != ny:
            e.kby *= -0.3
        e.x, e.y = cx, cy
        decay = math.exp(-KNOCKBACK_DECAY * dt)
        e.kbx *= decay
        e.kby *= decay
        if math.hypot(e.kbx, e.kby) < 0.3:
            e.kbx = e.kby = 0.0

    def _update_knockback_only(self, dt):
        for e in self.enemies + self.allies:
            e.flash = max(0.0, e.flash - dt)
            self._apply_knockback(e, dt)

    def _enemy_target(self, e, allies):
        """Soldiers break off to fight an ally close by; otherwise they, and always the Commander, want the player."""
        p = self.player
        if e.kind is COMMANDER or not allies:
            return p
        nearest = min(allies, key=lambda a: (a.x - e.x) ** 2 + (a.y - e.y) ** 2)
        d = math.hypot(nearest.x - e.x, nearest.y - e.y)
        if d < SKIRMISH_RANGE and d < math.hypot(p.x - e.x, p.y - e.y):
            return nearest
        return p

    # ----------------------------------------------------------- formations

    def _plan_formations(self, alive):
        """Gives every soldier in a squad a place to stand."""
        p = self.player
        boss = self.commander()
        squads = {}
        for e in alive:
            e.slot = None
            if e.squad:
                squads.setdefault(e.squad, []).append(e)
        for sq, members in squads.items():
            if sq.role in ('line', 'flank') and boss and len(members) <= sq.size * ROUT_FRACTION:
                sq.role = 'guard'
                self.add_log('A squad breaks and falls back', 'kill')
            elif sq.role == 'guard' and not boss:
                sq.role = 'ring'

        def bearing(members):
            cx = sum(e.x for e in members) / len(members)
            cy = sum(e.y for e in members) / len(members)
            return normalize(cx - p.x, cy - p.y)

        lines = [m for sq, m in squads.items() if sq.role == 'line']
        main = normalize(sum(bearing(m)[0] for m in lines), sum(bearing(m)[1] for m in lines))
        if main == (0.0, 0.0):
            main = bearing([boss]) if boss else (1.0, 0.0)
        ring = []
        for sq, members in squads.items():
            if sq.role == 'line':
                b = bearing(members)
                if b == (0.0, 0.0):
                    b = main
                axis = (-b[1], b[0])
                cx, cy = p.x + b[0] * LINE_RANGE, p.y + b[1] * LINE_RANGE
                members.sort(key=lambda e: (e.x - p.x) * axis[0] + (e.y - p.y) * axis[1])
                for i, e in enumerate(members):
                    offset = (i - (len(members) - 1) / 2) * FORMATION_SPACING
                    e.slot = (cx + axis[0] * offset, cy + axis[1] * offset)
            elif sq.role == 'flank':
                r = FLANK_RANGE
                # Swing round as far as the walls allow, or the flank piles up against the wall beside the player.
                for angle in (FLANK_ANGLE, 75.0, 50.0, 25.0):
                    fx, fy = rotate(main, angle * sq.side)
                    if 1.0 <= p.x + fx * r <= self.max_x - 1.0 and 1.0 <= p.y + fy * r <= self.max_y - 1.0:
                        break
                self._arc(members, p.x, p.y, r, math.atan2(fy, fx), FORMATION_SPACING / r)
            elif sq.role == 'guard':
                self._arc(members, boss.x, boss.y, GUARD_RANGE, 0.0, 2 * math.pi / len(members))
            else:
                ring.extend(members)
        if ring:
            self._arc(ring, p.x, p.y, RING_RANGE, 0.0, 2 * math.pi / len(ring))
        if boss and not boss.engaged:
            if boss.post is None:
                boss.post = (boss.x, boss.y)
            boss.slot = boss.post
        for e in alive:
            if e.slot:
                e.slot = self.clamp(*e.slot)

    @staticmethod
    def _arc(members, ox, oy, radius, centre, step):
        """Spreads members along an arc around (ox, oy) centred on angle `centre`, keeping their order around it."""
        members.sort(key=lambda e: (math.atan2(e.y - oy, e.x - ox) - centre + math.pi) % (2 * math.pi))
        for i, e in enumerate(members):
            a = centre + (i - (len(members) - 1) / 2) * step
            e.slot = (ox + math.cos(a) * radius, oy + math.sin(a) * radius)

    def _update_engagement(self, alive, dt):
        """Hands out the few places in the fight: the nearest ready soldier steps up when one frees."""
        p = self.player
        engaged = 0
        for e in alive:
            if e.engaged and e.squad:
                e.engaged_for += dt
                if e.engaged_for > ENGAGE_TIMEOUT and e.state != 'windup':
                    e.engaged, e.returning = False, True
                else:
                    engaged += 1
        if engaged >= MAX_ENGAGED or self.time < self.next_engage:
            return
        boss = self.commander()
        guards_fight = (boss is None or math.hypot(boss.x - p.x, boss.y - p.y) < GUARD_AGGRO
                        or all(e.squad.role == 'guard' for e in alive if e.squad))
        candidates = [e for e in alive if e.squad and not e.engaged and e.state == 'chase' and e.cooldown <= 0
                      and (guards_fight or e.squad.role != 'guard')]
        if candidates:
            e = min(candidates, key=lambda e: (e.x - p.x) ** 2 + (e.y - p.y) ** 2)
            e.engaged, e.engaged_for = True, 0.0
            self.next_engage = self.time + ENGAGE_GAP

    def _commander_advances(self, boss, alive):
        p = self.player
        return (math.hypot(boss.x - p.x, boss.y - p.y) < COMMANDER_AGGRO or boss.hp < boss.max_hp
                or not any(e.squad and e.squad.role != 'guard' for e in alive))

    def _update_enemies(self, dt):
        p = self.player
        alive = self.alive_enemies()
        allies = [a for a in self.allies if a.alive]
        bodies = alive + allies
        self._plan_formations(alive)
        self._update_engagement(alive, dt)
        attackers = sum(1 for e in alive if e.state == 'windup' and e.target is p and e.kind.uses_attack_slot)
        for e in self.enemies:
            e.flash = max(0.0, e.flash - dt)
            self._apply_knockback(e, dt)
            if not e.alive:
                e.corpse = max(0.0, e.corpse - dt)
                continue
            self._tick_status(e, dt)
            if not e.alive:
                continue
            if e.flee_at and e.hp <= e.max_hp * e.flee_at[0]:
                self._consider_flight(e)

            kind = e.kind
            slow = 1.0 - CHILL_SLOW * e.chill
            e.cooldown -= dt * slow
            if e.state != 'windup' or e.target is None:
                e.target = self._enemy_target(e, allies)
            target = e.target
            dx, dy = target.x - e.x, target.y - e.y
            dist = math.hypot(dx, dy) or 1e-6
            ux, uy = dx / dist, dy / dist
            vx = vy = 0.0
            seek = 0.0
            if e.state != 'stagger':
                e.facing = turn_towards(e.facing, (ux, uy), ENEMY_TURN_RATE * dt)

            if e.state == 'stagger':
                e.stagger -= dt
                if e.stagger <= 0 and not e.tumbling:
                    e.state = 'chase'
                    e.cooldown = max(e.cooldown, 0.4)
            elif e.state == 'windup':
                e.windup -= dt * slow
                if e.windup <= 0:
                    if dist <= kind.hit_range:
                        if target is p:
                            self._hurt_player(kind.damage)
                        elif target.alive:
                            self._hurt_ally(target, kind.damage)
                    if kind is COMMANDER:
                        self.effects.append(Effect(COMMANDER_SLAM, e.x, e.y, (1.0, 0.0)))
                        self.flash, self.flash_kind = 0.1, 'heavy'
                    e.state = 'chase'
                    e.cooldown = self.rng.uniform(*kind.cooldown)
                    if target is p and kind.uses_attack_slot:
                        attackers -= 1
                    if target is p and e.squad:
                        e.engaged, e.returning = False, True
            elif e.fleeing:
                gx, gy = self.door_point(e.fleeing, inset=0.5)
                gd = math.hypot(gx - e.x, gy - e.y)
                if gd <= FLEE_EXIT:
                    self._escape(e)
                    continue
                vx, vy = (gx - e.x) / gd * e.speed, (gy - e.y) / gd * e.speed
            else:
                if kind is COMMANDER and not e.engaged and self._commander_advances(e, alive):
                    e.engaged = True
                    self.add_log('The Commander advances!', 'hurt')
                loose = e.squad is None and kind is not COMMANDER
                fighting = loose or e.engaged or target is not p
                if fighting and dist > kind.reach * 0.8:
                    seek = 1.0
                elif not fighting and e.slot:
                    sx, sy = e.slot[0] - e.x, e.slot[1] - e.y
                    sd = math.hypot(sx, sy)
                    if sd < 1.0:
                        e.returning = False
                    if sd > 0.4:
                        pace = e.speed * min(1.0, sd / 1.5)
                        if not e.returning and math.hypot(e.slot[0] - p.x, e.slot[1] - p.y) > math.hypot(e.x - p.x, e.y - p.y) + 0.5:
                            pace *= RETREAT_FACTOR
                        vx += sx / sd * pace
                        vy += sy / sd * pace
                # Soldiers holding formation still strike a player who walks into reach.
                if dist <= kind.reach and e.cooldown <= 0 and (fighting or target is p):
                    if target is not p or not kind.uses_attack_slot:
                        e.state, e.windup = 'windup', kind.windup
                    elif attackers < MAX_ATTACKERS and self.time >= self.next_enemy_attack:
                        e.state, e.windup = 'windup', kind.windup
                        attackers += 1
                        self.next_enemy_attack = self.time + ENEMY_ATTACK_GAP

            vx += ux * e.speed * seek
            vy += uy * e.speed * seek

            sx = sy = 0.0
            for o in bodies:
                if o is e:
                    continue
                ox, oy = e.x - o.x, e.y - o.y
                od = math.hypot(ox, oy)
                radius = (kind.radius + o.kind.radius) * SEPARATION_FACTOR
                if od >= radius:
                    continue
                if od < 1e-3:
                    angle = self.rng.uniform(0, 2 * math.pi)
                    ox, oy, od = math.cos(angle), math.sin(angle), 1.0
                push = (radius - od) / radius
                sx += ox / od * push
                sy += oy / od * push
            space = PLAYER_PERSONAL_SPACE + kind.radius - INFANTRY.radius
            px, py = e.x - p.x, e.y - p.y
            pdist = math.hypot(px, py)
            if 1e-6 < pdist < space:
                push = (space - pdist) / space
                sx += px / pdist * push * 2
                sy += py / pdist * push * 2
            vx += sx * SEPARATION_STRENGTH
            vy += sy * SEPARATION_STRENGTH

            if e.state == 'windup':
                vx *= 0.3
                vy *= 0.3
            speed = math.hypot(vx, vy)
            limit = e.speed * 1.6
            if speed > limit:
                vx, vy = vx / speed * limit, vy / speed * limit
            if e.rooted > 0:
                vx = vy = 0.0
            e.x, e.y = self.clamp(e.x + vx * dt * slow, e.y + vy * dt * slow)
        self._resolve_overlaps(bodies)

    def _update_allies(self, dt):
        """Allies go after the nearest soldier and leave the Commander to the player."""
        targets = [e for e in self.enemies if e.alive and e.kind is not COMMANDER]
        for a in self.allies:
            a.flash = max(0.0, a.flash - dt)
            self._apply_knockback(a, dt)
            if not a.alive:
                a.corpse = max(0.0, a.corpse - dt)
                continue
            a.cooldown -= dt
            if a.state == 'windup':
                a.windup -= dt
                if a.windup <= 0:
                    t = a.target
                    if t.alive and math.hypot(t.x - a.x, t.y - a.y) <= a.kind.hit_range:
                        self._ally_hit(a, t)
                    a.state = 'chase'
                    a.cooldown = self.rng.uniform(*a.kind.cooldown)
                continue
            if not targets:
                continue
            t = a.target
            if not (t and t.alive and math.hypot(t.x - a.x, t.y - a.y) < ALLY_FOCUS_RANGE):
                t = a.target = min(targets, key=lambda e: (e.x - a.x) ** 2 + (e.y - a.y) ** 2)
            dist = math.hypot(t.x - a.x, t.y - a.y)
            if dist > a.kind.reach * 0.8:
                ux, uy = (t.x - a.x) / dist, (t.y - a.y) / dist
                a.x, a.y = self.clamp(a.x + ux * a.speed * dt, a.y + uy * a.speed * dt)
            if dist <= a.kind.reach and a.cooldown <= 0:
                a.state, a.windup, a.target = 'windup', a.kind.windup, t

    def _resolve_overlaps(self, alive):
        for i, a in enumerate(alive):
            for b in alive[i + 1:]:
                dx, dy = b.x - a.x, b.y - a.y
                d = math.hypot(dx, dy)
                spacing = a.kind.radius + b.kind.radius
                if d >= spacing:
                    continue
                if d < 1e-3:
                    angle = self.rng.uniform(0, 2 * math.pi)
                    dx, dy, d = math.cos(angle), math.sin(angle), 1.0
                # Lighter bodies get shoved out of the way of heavier ones.
                wa, wb = a.kind.knockback_taken, b.kind.knockback_taken
                overlap = spacing - d
                sa, sb = overlap * wa / (wa + wb), overlap * wb / (wa + wb)
                a.x, a.y = self.clamp(a.x - dx / d * sa, a.y - dy / d * sa)
                b.x, b.y = self.clamp(b.x + dx / d * sb, b.y + dy / d * sb)
