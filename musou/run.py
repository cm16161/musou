"""A run: a Slay the Spire style tree of missions from the first battle to the boss. Pure logic, no curses."""

import random
from dataclasses import dataclass, field, replace

from .game import (ALLY, ALLY_RESERVE, CAPTAIN_RESERVE, NEMESIS_NAMES, PLAYER_HP, STATUS_NAMES, STATUSES, Game,
                   Mission, draw_boons)

BATTLE, ELITE, REST, BOSS = 'battle', 'elite', 'rest', 'boss'
KIND_NAMES = {BATTLE: 'Battle', ELITE: 'Elite', REST: 'Rest', BOSS: 'Boss'}
KIND_GLYPHS = {BATTLE: 'B', ELITE: 'E', REST: 'R', BOSS: 'W'}

FLOORS = 6
# Node kinds each floor draws from (weighted by repetition). The floor before the boss is all rest,
# so every path gets one, and floor 3 always offers at least one.
FLOOR_KINDS = (
    (BATTLE,),
    (BATTLE, BATTLE, ELITE),
    (BATTLE, ELITE, REST),
    (BATTLE, BATTLE, ELITE),
    (REST,),
    (BOSS,),
)
FLOOR_WIDTH = (2, 4)
BRANCH_CHANCE = 0.5

BATTLE_BOARDS = ((2, 2), (3, 2), (2, 3), (4, 1), (5, 1))
ELITE_BOARDS = ((3, 2), (2, 3))
BATTLE_GARRISON = 14
ELITE_GARRISON = 18
BOSS_GARRISON = 20
ELITE_VETERANS = 1.5
BATTLE_TIME = 300.0
ELITE_TIME = 360.0
BOSS_TIME = 720.0

# Nemeses each kind of fight can field, drawn from those still at large.
NEMESIS_SLOTS = {BATTLE: 1, ELITE: 2, BOSS: 2}

REST_HEAL = 40
RECRUIT_ALLIES = 8
ELITE_CAPTAINS = 1


@dataclass(eq=False)
class Node:
    floor: int
    index: int
    kind: str
    board: tuple = None
    reward: str = None       # the status this node's boon offer favours
    seed: int = 0
    children: list = field(default_factory=list)

    @property
    def name(self):
        return KIND_NAMES[self.kind]

    @property
    def glyph(self):
        return KIND_GLYPHS[self.kind]

    def mission(self, board=None, garrison=None):
        """`board` and `garrison`, when given, override the node's own."""
        if self.kind == BOSS:
            m = Mission(3, 3, garrison=BOSS_GARRISON, time_limit=BOSS_TIME, warlord=True)
        elif self.kind == ELITE:
            m = Mission(*self.board, garrison=ELITE_GARRISON + self.floor, time_limit=ELITE_TIME,
                        veteran_scale=ELITE_VETERANS)
        else:
            m = Mission(*self.board, garrison=BATTLE_GARRISON + self.floor, time_limit=BATTLE_TIME)
        cols, rows = board or (m.cols, m.rows)
        return replace(m, cols=cols, rows=rows, garrison=garrison or m.garrison)

    def summary(self, board=None, garrison=None):
        """One line describing the fight and one describing the reward."""
        if self.kind == REST:
            return 'No fight', f'Recover {REST_HEAL} HP or recruit'
        m = self.mission(board, garrison)
        minutes = int(m.time_limit) // 60
        fight = f'{m.cols}x{m.rows}, {m.garrison}/chamber, {minutes}:00'
        if self.kind == BOSS:
            return fight, 'A Warlord. Win the run'
        reward = f'{STATUS_NAMES[self.reward]} boon'
        if self.kind == ELITE:
            reward += f' + {ELITE_CAPTAINS} captain'
        return fight, reward


@dataclass(frozen=True)
class Choice:
    """A non-boon reward option."""
    key: str
    name: str
    text: str


REST_CHOICES = (
    Choice('heal', 'Rest', f'Recover {REST_HEAL} HP'),
    Choice('recruit', 'Recruit', f'+{RECRUIT_ALLIES} allies and +1 captain'),
)


@dataclass
class RunStats:
    missions: int = 0
    time: float = 0.0
    defeated: int = 0
    damage_taken: int = 0


def build_floors(rng):
    """Floors of nodes, linked so every node is reachable, every non-boss node leads on, and no paths cross."""
    floors = []
    for f, kinds in enumerate(FLOOR_KINDS):
        width = 1 if kinds == (BOSS,) else rng.randint(*FLOOR_WIDTH)
        nodes = [Node(f, i, rng.choice(kinds)) for i in range(width)]
        if f == 2 and not any(n.kind == REST for n in nodes):
            rng.choice(nodes).kind = REST
        floors.append(nodes)
    for lower, upper in zip(floors, floors[1:]):
        a, b = len(lower), len(upper)
        # Node i covers the slice of the next floor it sits under; neighbouring slices share at most an end,
        # which is what keeps paths from crossing.
        spans = [[i * b // a, -(-(i + 1) * b // a) - 1] for i in range(a)]
        for i in range(a - 1):
            # Where two slices don't touch, either may reach over to the other's nearest node and still not cross.
            if spans[i][1] + 1 == spans[i + 1][0] and rng.random() < BRANCH_CHANCE:
                if rng.random() < 0.5:
                    spans[i][1] += 1
                else:
                    spans[i + 1][0] -= 1
        for node, (lo, hi) in zip(lower, spans):
            node.children = upper[lo:hi + 1]
    for nodes in floors:
        for n in nodes:
            n.seed = rng.randrange(1 << 30)
            if n.kind in (BATTLE, ELITE):
                n.board = rng.choice(ELITE_BOARDS if n.kind == ELITE else BATTLE_BOARDS)
                n.reward = rng.choice(STATUSES)
    return floors


class Run:
    def __init__(self, seed=None, board=None, garrison=None):
        """`board` and `garrison` override every fight's, for trying the run quickly on tiny fortresses."""
        self.board, self.garrison = board, garrison
        self.rng = random.Random(seed)
        self.floors = build_floors(self.rng)
        self.path = []             # nodes taken so far
        self.node = None           # the node being played
        self.hp = PLAYER_HP
        self.boons = {}
        self.upgrades = set()
        self.allies = ALLY_RESERVE
        self.captains = CAPTAIN_RESERVE
        self.stats = RunStats()
        self.usage = {}            # damage dealt with each weapon over the run, which nemeses learn to counter
        self.nemeses = []          # Commanders that fled and are still at large
        self.outcome = None        # 'won' or 'lost' once the run is over
        self.lost_to = None
        self.offer = []
        self.reward_title = ''
        self.log = []
        self._offer_boons('Choose a starting boon')

    # ------------------------------------------------------------------ map

    @property
    def floor(self):
        return len(self.path)

    def summary(self, node):
        return node.summary(self.board, self.garrison)

    def choices(self):
        return self.floors[0] if not self.path else self.path[-1].children

    def choose(self, index):
        """Pick the next node on the map."""
        if self.state != 'map' or not 0 <= index < len(self.choices()):
            return
        node = self.choices()[index]
        self.path.append(node)
        self.node = node
        if node.kind == REST:
            self.offer = list(REST_CHOICES)
            self.reward_title = 'Rest stop'

    @property
    def state(self):
        if self.outcome:
            return self.outcome
        if self.offer:
            return 'reward'
        if self.node is not None:
            return 'mission'
        return 'map'

    # -------------------------------------------------------------- mission

    def start(self, width, height):
        """The Game for the current node, carrying the run's HP, boons and army into it."""
        m = self.node.mission(self.board, self.garrison)
        slots = min(NEMESIS_SLOTS.get(self.node.kind, 0), len(self.nemeses))
        nemeses = tuple(self.rng.sample(self.nemeses, slots)) if slots else ()
        game = Game(width, height, self.node.seed,
                    replace(m, allies=self.allies, captains=self.captains, nemeses=nemeses))
        game.usage = dict(self.usage)
        game.player.hp = self.hp
        game.boons = dict(self.boons)
        game.upgrades = set(self.upgrades)
        game.add_log(f'Floor {self.floor}: {self.node.name}', 'title')
        return game

    def finish(self, game):
        """Take the result of the current node's mission."""
        node = self.node
        self.stats.missions += 1
        self.stats.time += game.time
        self.stats.defeated += game.stats.defeated
        self.stats.damage_taken += game.stats.damage_taken
        self.usage = dict(game.usage)
        if game.state != 'victory':
            self.lost_to = node
            self.outcome = 'lost'
            return
        self.hp = game.player.hp
        self.allies = game.reserve + sum(a.alive and a.kind is ALLY for a in game.allies)
        self.captains = game.captains_spare + sum(1 for r in game.rooms.values() if r.captain and r.captain.alive)
        self.node = None
        self._update_nemeses(game)
        if node.kind == BOSS:
            self.outcome = 'won'
            return
        if node.kind == ELITE:
            self.captains += ELITE_CAPTAINS
        self._offer_boons(f'{node.name} won: choose a boon', node.reward)

    def _update_nemeses(self, game):
        self.nemeses = [n for n in self.nemeses if n not in game.slain]
        for n in game.escaped:
            if n in self.nemeses:
                continue
            taken = {o.name for o in self.nemeses}
            if n.name in taken:
                n.name = self.rng.choice([name for name in NEMESIS_NAMES if name not in taken] or NEMESIS_NAMES)
            self.nemeses.append(n)

    # -------------------------------------------------------------- rewards

    def _offer_boons(self, title, status=None):
        self.offer = draw_boons(self.rng, self.boons, self.upgrades, status)
        self.reward_title = title

    def replaces(self, boon):
        return self.boons.get(boon.slot) if getattr(boon, 'slot', None) else None

    def pick(self, index):
        """Take one of the offered rewards."""
        if not 0 <= index < len(self.offer):
            return
        reward = self.offer[index]
        if isinstance(reward, Choice):
            if reward.key == 'heal':
                self.hp = min(PLAYER_HP, self.hp + REST_HEAL)
            else:
                self.allies += RECRUIT_ALLIES
                self.captains += 1
            self.node = None
        elif reward.slot:
            self.boons[reward.slot] = reward
        else:
            self.upgrades.add(reward.key)
        self.log.append(reward.name)
        self.offer = []
