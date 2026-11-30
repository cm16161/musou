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

ENEMY_COUNT = 30
ENEMY_GROUPS = 5
REINFORCE_THRESHOLD = 15
REINFORCE_WARNING = 2.5
REINFORCE_GROUP = 6
REINFORCE_MIN_DISTANCE = 20.0
WAVE_HP_GROWTH = 0.06
WAVE_SPEED_GROWTH = 0.03
WAVE_SCALE_CAP = 10
WAVE_HEAL = 20
ENEMY_HP = 54
ENEMY_SPEED = (4.5, 6.5)
ENEMY_REACH = 2.6
ENEMY_HIT_RANGE = 3.4
ENEMY_WINDUP = 0.45
ENEMY_COOLDOWN = (1.8, 3.2)
ENEMY_DAMAGE = 3
MAX_ATTACKERS = 3
ENEMY_ATTACK_GAP = 0.5
SEPARATION_RADIUS = 2.6
SEPARATION_STRENGTH = 18.0
MIN_SPACING = 2.2
PLAYER_PERSONAL_SPACE = 1.9
KNOCKBACK_DECAY = 7.0
METER_PER_KILL = 1.5
CORPSE_TIME = 1.6
END_SCREEN_DELAY = 1.2


@dataclass(frozen=True)
class AttackSpec:
    name: str
    shape: str            # 'arc' or 'circle'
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


LIGHT_1 = AttackSpec('Light', 'arc', 6.5, 50, 12, 2.5, 0.35, 0.0, 0.16, 0.6, 0.6, 0.16, 0.0)
LIGHT_2 = AttackSpec('Combo 2', 'arc', 8.0, 75, 18, 4.5, 0.5, 0.0, 0.30, 0.8, 0.5, 0.2, 0.03)
HEAVY = AttackSpec('Heavy', 'arc', 11.5, 70, 26, 10.0, 0.9, 0.2, 0.55, 1.0, 0.25, 0.3, 0.08)
MUSOU = AttackSpec('MUSOU', 'circle', 19.0, 180, 90, 16.0, 1.6, 0.0, 0.6, 0.0, 0.0, 0.7, 0.15)

DIRECTION_NAMES = {
    (0, -1): 'N', (1, -1): 'NE', (1, 0): 'E', (1, 1): 'SE',
    (0, 1): 'S', (-1, 1): 'SW', (-1, 0): 'W', (-1, -1): 'NW',
}


def in_area(spec, dx, dy, aim):
    dist = math.hypot(dx, dy)
    if dist > spec.reach:
        return False
    if spec.shape == 'circle' or dist < 1.0:
        return True
    cos = (dx * aim[0] + dy * aim[1]) / dist
    return cos >= math.cos(math.radians(spec.half_angle))


def cell_center(x, y):
    return int(x) + 0.5, (int(y / ASPECT) + 0.5) * ASPECT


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
        self.combo_stage = 0
        self.combo_timer = 0.0
        self.current = None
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
    def __init__(self, x, y, rng, wave=1):
        level = min(wave, WAVE_SCALE_CAP) - 1
        self.x, self.y = x, y
        self.hp = round(ENEMY_HP * (1 + WAVE_HP_GROWTH * level))
        self.alive = True
        self.state = 'chase'      # chase | windup | stagger
        self.speed = rng.uniform(*ENEMY_SPEED) * (1 + WAVE_SPEED_GROWTH * level)
        self.cooldown = rng.uniform(0.5, 2.5)
        self.windup = 0.0
        self.stagger = 0.0
        self.kbx = self.kby = 0.0
        self.flash = 0.0
        self.corpse = 0.0
        self.orbit = rng.choice((-1, 1))

    @property
    def tumbling(self):
        return math.hypot(self.kbx, self.kby) > 3.0

    def knock(self, direction, distance, stagger):
        self.kbx = direction[0] * distance * KNOCKBACK_DECAY
        self.kby = direction[1] * distance * KNOCKBACK_DECAY
        self.state = 'stagger'
        self.stagger = max(self.stagger, stagger)


@dataclass
class Effect:
    spec: AttackSpec
    x: float
    y: float
    aim: tuple
    sweep: int = 1
    t: float = 0.0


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
    wave: int = 1
    damage_dealt: int = 0
    damage_taken: int = 0
    attacks: int = 0
    musou_used: int = 0


class Game:
    def __init__(self, width, height, seed=None):
        self.rng = random.Random(seed)
        self.width, self.height = width, height
        self.player = Player(width / 2, height * ASPECT / 2)
        self.enemies = self._spawn()
        self.effects = []
        self.floaters = []
        self.log = deque(maxlen=5)
        self.stats = Stats()
        self.state = 'playing'
        self.end_delay = END_SCREEN_DELAY
        self.time = 0.0
        self.hitstop = 0.0
        self.flash = 0.0
        self.flash_kind = None
        self.last_result = None
        self.move = (0, 0)
        self.buffered = None
        self.next_enemy_attack = 0.0
        self._damage_log = None
        self.reinforce_timer = 0.0
        self.reinforce_points = []
        self.add_log('Battle start! 30 infantry incoming', 'info')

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
        for e in self.enemies:
            e.x, e.y = self.clamp(e.x, e.y)

    def _spawn(self):
        rng = self.rng
        cx, cy = self.player.x, self.player.y
        enemies = []
        offset = rng.uniform(0, 2 * math.pi)
        for g in range(ENEMY_GROUPS):
            angle = offset + g * 2 * math.pi / ENEMY_GROUPS + rng.uniform(-0.3, 0.3)
            gx = cx + math.cos(angle) * self.width * 0.38
            gy = cy + math.sin(angle) * self.height * ASPECT * 0.38
            count = ENEMY_COUNT // ENEMY_GROUPS + (1 if g < ENEMY_COUNT % ENEMY_GROUPS else 0)
            for _ in range(count):
                x, y = self.clamp(gx + rng.uniform(-3.5, 3.5), gy + rng.uniform(-3.5, 3.5))
                enemies.append(Enemy(x, y, rng))
        return enemies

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
        alive = len(self.alive_enemies())
        if not self.reinforce_points:
            if alive <= REINFORCE_THRESHOLD:
                groups = math.ceil((ENEMY_COUNT - alive) / REINFORCE_GROUP)
                self.reinforce_points = [self._edge_point() for _ in range(groups)]
                self.reinforce_timer = REINFORCE_WARNING
                self.add_log(f'Wave {self.stats.wave + 1}: reinforcements!', 'hurt')
            return
        self.reinforce_timer -= dt
        if self.reinforce_timer > 0:
            return
        self.stats.wave += 1
        healed = min(WAVE_HEAL, PLAYER_HP - self.player.hp)
        self.player.hp += healed
        if healed:
            self.add_log(f'Second wind: +{healed} HP', 'kill')
        remaining = ENEMY_COUNT - alive
        for i, (gx, gy) in enumerate(self.reinforce_points):
            count = math.ceil(remaining / (len(self.reinforce_points) - i))
            for _ in range(count):
                x, y = self.clamp(gx + self.rng.uniform(-3, 3), gy + self.rng.uniform(-3, 3))
                self.enemies.append(Enemy(x, y, self.rng, self.stats.wave))
            remaining -= count
        self.reinforce_points = []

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
        if kind == 'light':
            spec = LIGHT_2 if p.combo_stage == 1 and p.combo_timer > 0 else LIGHT_1
        elif kind == 'heavy':
            spec = HEAVY
        else:
            if p.meter < 100:
                return
            spec = MUSOU
            p.meter = 0.0
            p.invulnerable = spec.effect_time + spec.recovery
        self._start_attack(spec)

    def _start_attack(self, spec):
        p = self.player
        p.current = spec
        p.startup = spec.startup
        p.busy = spec.startup + spec.recovery
        if spec is LIGHT_1:
            p.combo_stage, p.combo_timer = 1, spec.recovery + COMBO_WINDOW
        elif spec is LIGHT_2:
            p.combo_stage, p.combo_timer = 2, 0.0
        else:
            p.combo_stage, p.combo_timer = 0, 0.0
        if spec.startup <= 0:
            self._strike(spec)

    # --------------------------------------------------------------- combat

    def _strike(self, spec):
        p = self.player
        hits = kills = damage = 0
        for e in self.enemies:
            if not e.alive:
                continue
            ex, ey = cell_center(e.x, e.y)
            dx, dy = ex - p.x, ey - p.y
            if not in_area(spec, dx, dy, p.aim):
                continue
            dealt = min(spec.damage, e.hp)
            e.hp -= spec.damage
            damage += dealt
            hits += 1
            radial = normalize(dx, dy) if math.hypot(dx, dy) > 0.1 else p.aim
            if spec.shape == 'arc':
                direction = normalize(radial[0] + p.aim[0] * 0.8, radial[1] + p.aim[1] * 0.8)
            else:
                direction = radial
            e.knock(direction, spec.knockback * self.rng.uniform(0.85, 1.15), spec.stagger)
            e.flash = 0.15
            if e.hp <= 0:
                e.alive = False
                e.corpse = CORPSE_TIME
                kills += 1

        was_full = p.meter >= 100
        if spec is not MUSOU:
            p.meter = min(100.0, p.meter + hits * spec.meter_per_hit + kills * METER_PER_KILL)
        s = self.stats
        s.attacks += 1
        s.hits += hits
        s.best_hits = max(s.best_hits, hits)
        s.damage_dealt += damage
        s.defeated += kills
        if spec is MUSOU:
            s.musou_used += 1
        self.last_result = AttackResult(spec.name, hits, kills, damage)

        sweep = -1 if spec is LIGHT_2 else 1
        self.effects.append(Effect(spec, p.x, p.y, p.aim, sweep))
        if hits:
            self.hitstop = max(self.hitstop, spec.hitstop)
        if spec is HEAVY:
            self.flash, self.flash_kind = 0.12, 'heavy'
        elif spec is MUSOU:
            self.flash, self.flash_kind = spec.effect_time, 'musou'

        style = {'Light': 'light', 'Combo 2': 'light', 'Heavy': 'heavy', 'MUSOU': 'musou'}[spec.name]
        if hits:
            self.add_log(f'{spec.name}: {hits} hit, {damage} dmg', style)
            label = f'{hits} HIT' + ('S' if hits > 1 else '') + ('!' if hits >= 5 else '')
            if spec is MUSOU:
                label = f'MUSOU x{hits}!'
            self.floaters.append(Floater(label, p.x, p.y - ASPECT * 1.5, style))
        else:
            self.add_log(f'{spec.name}: miss', 'dim')
        if kills:
            self.add_log(f'Defeated {kills} infantry', 'kill')
            self.floaters.append(Floater(f'KO x{kills}', p.x, p.y + ASPECT * 1.5, 'kill', 1.0))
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

    # --------------------------------------------------------------- update

    def update(self, dt):
        self._update_effects(dt)
        if self.state != 'playing':
            self._update_knockback_only(dt)
            return
        self.time += dt
        self._update_player(dt)
        if self.hitstop > 0:
            self.hitstop -= dt
        else:
            self._update_enemies(dt)
        self._update_reinforcements(dt)
        self.enemies = [e for e in self.enemies if e.alive or e.corpse > 0 or e.kbx or e.kby]

    def _update_effects(self, dt):
        if self.state != 'playing':
            self.end_delay = max(0.0, self.end_delay - dt)
        self.flash = max(0.0, self.flash - dt)
        for e in self.effects:
            e.t += dt
        self.effects = [e for e in self.effects if e.t < e.spec.effect_time]
        for f in self.floaters:
            f.t += dt
        self.floaters = [f for f in self.floaters if f.t < f.duration]

    def _update_player(self, dt):
        p = self.player
        p.hurt_flash = max(0.0, p.hurt_flash - dt)
        p.invulnerable = max(0.0, p.invulnerable - dt)
        p.combo_timer = max(0.0, p.combo_timer - dt)
        if p.combo_stage == 1 and p.combo_timer <= 0:
            p.combo_stage = 0

        if p.current and p.startup > 0:
            p.startup -= dt
            if p.startup <= 0:
                self._strike(p.current)
        if p.busy > 0:
            p.busy -= dt
            if p.busy <= 0:
                p.current = None
                if p.combo_stage == 2:
                    p.combo_stage = 0

        if self.buffered:
            kind, remaining = self.buffered
            remaining -= dt
            self.buffered = (kind, remaining) if remaining > 0 else None
            self._try_buffered()

        mx, my = normalize(*self.move)
        factor = p.current.move_factor if p.current else 1.0
        p.x, p.y = self.clamp(p.x + mx * PLAYER_SPEED * factor * dt,
                              p.y + my * PLAYER_SPEED * factor * dt)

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
        for e in self.enemies:
            e.flash = max(0.0, e.flash - dt)
            self._apply_knockback(e, dt)

    def _update_enemies(self, dt):
        p = self.player
        alive = self.alive_enemies()
        attackers = sum(1 for e in alive if e.state == 'windup')
        for e in self.enemies:
            e.flash = max(0.0, e.flash - dt)
            self._apply_knockback(e, dt)
            if not e.alive:
                e.corpse = max(0.0, e.corpse - dt)
                continue

            e.cooldown -= dt
            dx, dy = p.x - e.x, p.y - e.y
            dist = math.hypot(dx, dy) or 1e-6
            ux, uy = dx / dist, dy / dist
            vx = vy = 0.0
            seek = 0.0

            if e.state == 'stagger':
                e.stagger -= dt
                if e.stagger <= 0 and not e.tumbling:
                    e.state = 'chase'
                    e.cooldown = max(e.cooldown, 0.4)
            elif e.state == 'windup':
                e.windup -= dt
                if e.windup <= 0:
                    if dist <= ENEMY_HIT_RANGE:
                        self._hurt_player(ENEMY_DAMAGE)
                    e.state = 'chase'
                    e.cooldown = self.rng.uniform(*ENEMY_COOLDOWN)
                    attackers -= 1
            else:
                if dist > ENEMY_REACH * 0.8:
                    seek = 1.0
                if dist <= ENEMY_REACH and e.cooldown <= 0 and attackers < MAX_ATTACKERS \
                        and self.time >= self.next_enemy_attack:
                    e.state = 'windup'
                    e.windup = ENEMY_WINDUP
                    attackers += 1
                    self.next_enemy_attack = self.time + ENEMY_ATTACK_GAP

            vx += ux * e.speed * seek
            vy += uy * e.speed * seek

            sx = sy = 0.0
            crowd = 0
            for o in alive:
                if o is e:
                    continue
                ox, oy = e.x - o.x, e.y - o.y
                od = math.hypot(ox, oy)
                if od >= SEPARATION_RADIUS:
                    continue
                crowd += 1
                if od < 1e-3:
                    angle = self.rng.uniform(0, 2 * math.pi)
                    ox, oy, od = math.cos(angle), math.sin(angle), 1.0
                push = (SEPARATION_RADIUS - od) / SEPARATION_RADIUS
                sx += ox / od * push
                sy += oy / od * push
            if dist < PLAYER_PERSONAL_SPACE:
                push = (PLAYER_PERSONAL_SPACE - dist) / PLAYER_PERSONAL_SPACE
                sx -= ux * push * 2
                sy -= uy * push * 2
            vx += sx * SEPARATION_STRENGTH
            vy += sy * SEPARATION_STRENGTH

            # Crowded enemies near the player slide sideways so the mob wraps
            # around the player instead of piling up on the approach side.
            if e.state == 'chase' and crowd and dist < 7:
                vx += -uy * e.orbit * e.speed * 0.6
                vy += ux * e.orbit * e.speed * 0.6

            if e.state == 'windup':
                vx *= 0.3
                vy *= 0.3
            speed = math.hypot(vx, vy)
            limit = e.speed * 1.6
            if speed > limit:
                vx, vy = vx / speed * limit, vy / speed * limit
            e.x, e.y = self.clamp(e.x + vx * dt, e.y + vy * dt)
        self._resolve_overlaps(alive)

    def _resolve_overlaps(self, alive):
        for i, a in enumerate(alive):
            for b in alive[i + 1:]:
                dx, dy = b.x - a.x, b.y - a.y
                d = math.hypot(dx, dy)
                if d >= MIN_SPACING:
                    continue
                if d < 1e-3:
                    angle = self.rng.uniform(0, 2 * math.pi)
                    dx, dy, d = math.cos(angle), math.sin(angle), 1.0
                shift = (MIN_SPACING - d) / 2
                a.x, a.y = self.clamp(a.x - dx / d * shift, a.y - dy / d * shift)
                b.x, b.y = self.clamp(b.x + dx / d * shift, b.y + dy / d * shift)
