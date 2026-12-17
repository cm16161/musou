"""Curses renderer for the battlefield and HUD."""

import curses
import math
import textwrap

from .game import (ASPECT, CAPTAIN, COMMANDER, COMMANDER_SLAM, PERK_TEXT, PLAYER_HP, TRAIT_NAMES, TRAIT_WEAPON,
                   VETERAN, WEAPONS, in_area)
from .run import FLOORS as RUN_FLOORS

HUD_WIDTH = 34
RUN_MAP_WIDTH = 40
RUN_NODE_SPACING = 9
RUN_FLOOR_GAP = 3
MIN_FIELD_W, MAX_FIELD_W = 30, 72
MIN_FIELD_H, MAX_FIELD_H = 12, 26
MIN_COLS = MIN_FIELD_W + 2 + 1 + HUD_WIDTH
MIN_ROWS = MIN_FIELD_H + 2

AIM_GLYPHS = {
    (0, -1): '|', (0, 1): '|', (1, 0): '-', (-1, 0): '-',
    (1, -1): '/', (-1, 1): '/', (1, 1): '\\', (-1, -1): '\\',
}

STATUS_SHORT = {'burn': 'Brn', 'chill': 'Chl', 'shock': 'Shk', 'poison': 'Psn', 'nature': 'Nat'}

KIND_STYLES = {'light': 'light', 'heavy': 'heavy', 'musou': 'musou', 'enemy': 'hurt'}


def direction_glyph(dx, dy):
    """Line glyph closest to a direction given in visual units."""
    angle = math.degrees(math.atan2(dy, dx)) % 180
    return '-' if angle < 22.5 or angle >= 157.5 else '\\' if angle < 67.5 else '|' if angle < 112.5 else '/'


STYLES = {
    # name: (fg, extra attrs)
    'border': (curses.COLOR_WHITE, 0),
    'player': (curses.COLOR_CYAN, curses.A_BOLD),
    'aim': (curses.COLOR_CYAN, 0),
    'enemy': (curses.COLOR_RED, 0),
    'veteran': (curses.COLOR_WHITE, curses.A_BOLD),
    'commander': (curses.COLOR_MAGENTA, curses.A_BOLD),
    'windup': (curses.COLOR_YELLOW, curses.A_BOLD),
    'stagger': (curses.COLOR_MAGENTA, 0),
    'tumble': (curses.COLOR_MAGENTA, curses.A_BOLD),
    'dead': (curses.COLOR_WHITE, curses.A_DIM),
    'light': (curses.COLOR_YELLOW, 0),
    'heavy': (curses.COLOR_RED, curses.A_BOLD),
    'musou': (curses.COLOR_CYAN, curses.A_BOLD),
    'kill': (curses.COLOR_GREEN, curses.A_BOLD),
    'hurt': (curses.COLOR_RED, curses.A_BOLD),
    'info': (curses.COLOR_WHITE, 0),
    'dim': (curses.COLOR_WHITE, curses.A_DIM),
    'hp_ok': (curses.COLOR_GREEN, curses.A_BOLD),
    'hp_mid': (curses.COLOR_YELLOW, curses.A_BOLD),
    'hp_low': (curses.COLOR_RED, curses.A_BOLD),
    'title': (curses.COLOR_YELLOW, curses.A_BOLD),
}


def field_size(rows, cols):
    width = max(MIN_FIELD_W, min(MAX_FIELD_W, cols - HUD_WIDTH - 3))
    height = max(MIN_FIELD_H, min(MAX_FIELD_H, rows - 2))
    return width, height


def bar(value, maximum, width):
    filled = int(round(width * max(0, min(value, maximum)) / maximum))
    return '#' * filled + '-' * (width - filled)


class Renderer:
    def __init__(self, scr):
        self.scr = scr
        self.attrs = {}
        colour = curses.has_colors()
        if colour:
            curses.start_color()
            try:
                curses.use_default_colors()
                background = -1
            except curses.error:
                background = curses.COLOR_BLACK
        for i, (name, (fg, extra)) in enumerate(STYLES.items(), start=1):
            if colour:
                curses.init_pair(i, fg, background)
                self.attrs[name] = curses.color_pair(i) | extra
            else:
                self.attrs[name] = extra
        self.frame = 0

    def put(self, y, x, text, style='info', extra=0):
        rows, cols = self.scr.getmaxyx()
        if y < 0 or y >= rows or x >= cols:
            return
        if x < 0:
            text, x = text[-x:], 0
        text = text[:cols - x]
        try:
            self.scr.addstr(y, x, text, self.attrs[style] | extra)
        except curses.error:
            pass  # writing the bottom-right cell raises after it succeeds

    def cell(self, game, x, y, glyph, style, extra=0):
        col, row = int(x), int(y / ASPECT)
        if 0 <= col < game.width and 0 <= row < game.height:
            self.put(row + 1, col + 1, glyph, style, extra)

    def draw(self, game, footer='R restart    Q quit'):
        self.footer = footer
        self.frame += 1
        self.scr.erase()
        rows, cols = self.scr.getmaxyx()
        if cols < MIN_COLS or rows < MIN_ROWS:
            self.put(0, 0, f'Terminal too small: need {MIN_COLS}x{MIN_ROWS}, have {cols}x{rows}')
            self.put(1, 0, 'Resize the window or press Q to quit.')
        else:
            self._border(game)
            self._doors(game)
            self._effects(game)
            self._entities(game)
            self._projectiles(game)
            self._arcs(game)
            self._floaters(game)
            self._hud(game, game.width + 3)
            if game.state == 'boon':
                self._boon_menu(game)
            elif game.state != 'playing' and game.end_delay <= 0:
                self._overlay(game)
        self.scr.noutrefresh()
        curses.doupdate()

    # ------------------------------------------------------------ battlefield

    def _border(self, game):
        w, h = game.width, game.height
        style, extra = 'border', 0
        if game.flash > 0 and game.flash_kind in ('musou', 'musou_border'):
            style, extra = 'musou', (curses.A_REVERSE if self.frame % 4 < 2 else 0)
        elif game.flash > 0 and game.flash_kind == 'heavy':
            style = 'heavy'
        elif game.player.hurt_flash > 0:
            style = 'hurt'
        self.put(0, 0, '#' * (w + 2), style, extra)
        self.put(h + 1, 0, '#' * (w + 2), style, extra)
        for r in range(1, h + 1):
            self.put(r, 0, '#', style, extra)
            self.put(r, w + 1, '#', style, extra)
        if game.flash > game.flash_total - 0.12 and game.flash_kind == 'musou':
            for r in range(1, h + 1):
                self.put(r, 1, ' ' * w, 'musou', curses.A_REVERSE)

    def _doors(self, game):
        w, h = game.width, game.height
        arrows = {'N': '^', 'S': 'v', 'W': '<', 'E': '>'}
        for side in game.doors():
            lo, hi = game.door_cells(side)
            beyond = game.neighbour(side)
            glyph, style = arrows[side], 'kill' if beyond.claimed else 'hurt'
            extra = curses.A_BOLD if not beyond.claimed and self.frame % 16 < 8 else 0
            for i in range(lo, hi + 1):
                if side == 'N':
                    self.put(0, i + 1, glyph, style, extra)
                elif side == 'S':
                    self.put(h + 1, i + 1, glyph, style, extra)
                elif side == 'W':
                    self.put(i + 1, 0, glyph, style, extra)
                else:
                    self.put(i + 1, w + 1, glyph, style, extra)
        self.put(0, 2, f' {game.room.name} ', 'kill' if game.room.claimed else 'hurt', curses.A_BOLD)

    def _effect_cells(self, game, x, y, reach):
        for row in range(max(0, int((y - reach) / ASPECT) - 1), min(game.height, int((y + reach) / ASPECT) + 2)):
            for col in range(max(0, int(x - reach) - 1), min(game.width, int(x + reach) + 2)):
                yield col, row, col + 0.5 - x, (row + 0.5) * ASPECT - y

    def _effects(self, game):
        p = game.player
        charging = p.current
        if charging and charging.kind == 'heavy' and p.startup > 0 and not (charging.dash and charging.shape != 'line'):
            ox, oy = (p.x, p.y) if charging.shape in ('arc', 'circle') else self._cell_centre(p)
            ox, oy = ox + p.aim[0] * charging.offset, oy + p.aim[1] * charging.offset
            for col, row, dx, dy in self._effect_cells(game, ox, oy, charging.reach):
                if in_area(charging, dx, dy, p.aim) and (col + row) % 2 == 0:
                    self.put(row + 1, col + 1, '.', 'heavy', curses.A_DIM)

        for fx in game.effects:
            spec = fx.spec
            progress = fx.t / spec.effect_time
            style = KIND_STYLES[spec.kind]
            extra = curses.A_BOLD if fx.sweep < 0 or spec is COMMANDER_SLAM else 0
            if spec.shape == 'line':
                self._thrust(game, fx, progress, style)
                continue
            for col, row, dx, dy in self._effect_cells(game, fx.x, fx.y, spec.reach):
                dist = math.hypot(dx, dy)
                if not in_area(spec, dx, dy, fx.aim):
                    continue
                glyph = None
                if spec.shape == 'circle':
                    radius = spec.reach * min(1.0, progress * 1.8)
                    if abs(dist - radius) < 1.4:
                        glyph = '*'
                    elif dist < radius and (col * 7 + row * 3 + self.frame) % 5 == 0:
                        glyph = '+'
                elif spec.kind == 'heavy':
                    if dist <= spec.reach * min(1.0, progress * 3.5):
                        glyph = '*' if progress < 0.65 else '.'
                else:
                    angle = math.atan2(fx.aim[0] * dy - fx.aim[1] * dx, fx.aim[0] * dx + fx.aim[1] * dy)
                    u = (angle / math.radians(spec.half_angle) + 1) / 2
                    if fx.sweep < 0:
                        u = 1 - u
                    head = progress * 1.5
                    if head - 0.75 <= u <= head:
                        glyph = '*'
                if glyph:
                    self.put(row + 1, col + 1, glyph, style, extra)

    @staticmethod
    def _cell_centre(p):
        return int(p.x) + 0.5, (int(p.y / ASPECT) + 0.5) * ASPECT

    def _thrust(self, game, fx, progress, style):
        spec = fx.spec
        head = spec.reach * min(1.0, progress * 3.0)
        shaft = direction_glyph(*fx.aim)
        for col, row, dx, dy in self._effect_cells(game, fx.x, fx.y, spec.reach + spec.width):
            if not in_area(spec, dx, dy, fx.aim):
                continue
            along = dx * fx.aim[0] + dy * fx.aim[1]
            if along > head or along < 0.5:
                continue
            if spec.kind == 'musou':
                glyph = '*' if head - along < 3 or (col * 7 + row * 3 + self.frame) % 4 == 0 else '='
            else:
                glyph = '*' if head - along < 1.5 and progress < 0.5 else shaft
            self.put(row + 1, col + 1, glyph, style, curses.A_BOLD if progress < 0.5 else 0)

    def _arcs(self, game):
        for a in game.arcs:
            steps = max(1, int(math.hypot(a.x2 - a.x1, (a.y2 - a.y1) / ASPECT)))
            for i in range(steps + 1):
                t = i / steps
                self.cell(game, a.x1 + (a.x2 - a.x1) * t, a.y1 + (a.y2 - a.y1) * t, '~', 'light', curses.A_BOLD)

    def _projectiles(self, game):
        for arrow in game.projectiles:
            style = KIND_STYLES[arrow.strike.spec.kind]
            self.cell(game, arrow.x, arrow.y, direction_glyph(arrow.dx, arrow.dy), style, curses.A_BOLD)

    def _entities(self, game):
        p = game.player
        if game.reinforce_points and self.frame % 8 < 5:
            for x, y in game.reinforce_points:
                self.cell(game, x, y, '!', 'hurt', curses.A_REVERSE | curses.A_BOLD)

        for e in game.enemies + game.allies:
            if not e.alive and e.corpse > 0:
                self.cell(game, e.x, e.y, 'X', 'dead')

        for a in game.allies:
            if a.alive:
                glyph = a.kind.windup_glyph if a.state == 'windup' else a.kind.glyph
                extra = curses.A_REVERSE if a.flash > 0 or (a.kind is CAPTAIN and a.state == 'windup') else 0
                if a.kind is CAPTAIN:
                    extra |= curses.A_BOLD
                self.cell(game, a.x, a.y, glyph, 'kill', extra)

        ax, ay = p.aim_cell
        self.cell(game, p.x + ax, p.y + ay * ASPECT, AIM_GLYPHS[p.aim_cell], 'aim', curses.A_BOLD)

        boss = game.commander()
        if boss and boss.state == 'windup':
            self._slam_telegraph(game, boss)

        order = {'stagger': 0, 'chase': 1, 'windup': 2}
        alive = [e for e in game.enemies if e.alive and e is not boss]
        for e in sorted(alive, key=lambda e: order[e.state]):
            kind = e.kind
            if e.tumbling:
                glyph, style = '%', 'tumble'
            elif e.state == 'stagger':
                glyph, style = kind.glyph, 'stagger'
            elif e.state == 'windup':
                glyph, style = kind.windup_glyph, 'windup'
            else:
                glyph, style = kind.glyph, 'veteran' if kind is VETERAN else 'enemy'
            extra = curses.A_REVERSE | curses.A_BOLD if e.flash > 0 else curses.A_BOLD if e.engaged else 0
            if not e.tumbling and e.state != 'windup' and not e.flash:
                if e.frozen > 0:
                    style, extra = 'musou', curses.A_REVERSE
                elif e.chill:
                    style = 'aim'
                elif e.burn > 0 and self.frame % 6 < 3:
                    style = 'light'
                elif e.poison and self.frame % 8 < 4:
                    style = 'kill'
                if e.rooted > 0:
                    extra |= curses.A_UNDERLINE
            self.cell(game, e.x, e.y, glyph, style, extra)

        if boss:
            extra = curses.A_REVERSE if boss.flash > 0 or boss.state == 'windup' else 0
            style = 'hurt' if boss.state == 'windup' else 'stagger' if boss.state == 'stagger' else 'commander'
            if boss.fleeing and self.frame % 6 < 3:
                style = 'title'
            for i, glyph in enumerate('{W}' if boss.warlord else '{C}'):
                self.cell(game, boss.x - 1 + i, boss.y, glyph, style, extra)

        if p.hurt_flash > 0:
            self.cell(game, p.x, p.y, '@', 'hurt', curses.A_REVERSE)
        elif p.invulnerable > 0:
            self.cell(game, p.x, p.y, '@', 'musou', curses.A_REVERSE)
        else:
            self.cell(game, p.x, p.y, '@', 'player')

    def _slam_telegraph(self, game, boss):
        reach = COMMANDER_SLAM.reach
        charged = 1 - boss.windup / COMMANDER.windup
        for col, row, dx, dy in self._effect_cells(game, boss.x, boss.y, reach):
            dist = math.hypot(dx, dy)
            if dist > reach:
                continue
            if dist > reach - 1.2:
                if self.frame % 4 < 3:
                    self.put(row + 1, col + 1, '.', 'hurt', curses.A_BOLD)
            elif dist <= reach * charged and (col + row) % 2 == 0:
                self.put(row + 1, col + 1, '.', 'hurt', curses.A_DIM)

    def _floaters(self, game):
        for f in game.floaters:
            row = int(f.y / ASPECT) - int(f.t * 3)
            col = int(f.x) - len(f.text) // 2
            col = max(0, min(game.width - len(f.text), col))
            if 0 <= row < game.height:
                self.put(row + 1, col + 1, f.text, f.style, curses.A_BOLD)
        if game.reinforce_points:
            banner = f' REINFORCEMENTS: WAVE {game.room_wave + 2} '
            self.put(game.height + 1, max(1, (game.width + 2 - len(banner)) // 2), banner, 'hurt', curses.A_BOLD)
        if game.flash > 0 and game.flash_kind == 'musou':
            banner = ' !!! MUSOU !!! '
            self.put(0, max(1, (game.width + 2 - len(banner)) // 2), banner, 'musou', curses.A_REVERSE)

    # -------------------------------------------------------------------- HUD

    def _hud(self, game, x):
        p = game.player
        y = 0
        line = lambda text, style='info', extra=0: self.put(y, x, text, style, extra)

        line('MUSOU COMBAT PROTOTYPE', 'title')
        self._clock(game, x + HUD_WIDTH - 11, y)
        y += 1
        hp_style = 'hp_ok' if p.hp > 50 else 'hp_mid' if p.hp > 25 else 'hp_low'
        line('HP    ')
        self.put(y, x + 6, f'[{bar(p.hp, PLAYER_HP, 18)}] {p.hp:3d}', hp_style)
        y += 1
        line('MUSOU ')
        if p.meter >= 100:
            blink = curses.A_REVERSE if self.frame % 10 < 5 else 0
            self.put(y, x + 6, f'[{bar(100, 100, 18)}] READY', 'musou', blink)
        else:
            self.put(y, x + 6, f'[{bar(p.meter, 100, 18)}] {int(p.meter):3d}%', 'musou')
        y += 1
        line(f'Aim   {p.aim_name:<2} {AIM_GLYPHS[p.aim_cell]}', 'aim', curses.A_BOLD)

        if p.current and p.startup > 0:
            action, style = f'{p.current.name} (charging)', KIND_STYLES[p.current.kind]
        elif p.current:
            action, style = f'{p.current.name} (recovery)', KIND_STYLES[p.current.kind]
        else:
            action, style = 'Ready', 'info'
        if len(action) > HUD_WIDTH - 11:
            action = p.current.name
        self.put(y, x + 11, action[:HUD_WIDTH - 11], style)
        y += 1
        line('Wpn')
        shown = game.pending_weapon or p.weapon
        self.put(y, x + 6, shown.name, 'light' if game.pending_weapon else 'player')
        col = x + 15
        for i, weapon in enumerate(WEAPONS, start=1):
            current = weapon is p.weapon
            pending = weapon is game.pending_weapon
            self.put(y, col, str(i), 'player' if current else 'light' if pending else 'dim',
                     curses.A_REVERSE if current else 0)
            col += 2
        y += 1
        line('Combo ')
        chain = len(p.weapon.lights)
        col = x + 6
        for stage in range(1, chain + 1):
            done = p.combo_stage >= stage
            self.put(y, col, f'[{stage}]', 'light' if done else 'dim', curses.A_BOLD if p.combo_stage == stage else 0)
            col += 3
            if stage < chain:
                self.put(y, col, '>', 'dim')
                col += 1
        if p.combo_stage and p.combo_timer > 0:
            self.put(y, col + 1, '~' * min(x + HUD_WIDTH - col - 1, int(p.combo_timer * 12)), 'light')
        y += 1
        finisher = game.next_finisher()
        stage = p.weapon.finishers.index(finisher) + 1
        line('  H > ', 'dim')
        self.put(y, x + 6, f'C{stage} {finisher.name}', 'heavy' if stage > 1 else 'dim',
                 curses.A_BOLD if stage > 1 else 0)
        y += 1

        room = game.room
        if room.claimed:
            line(f'Room  {room.name} (yours)'[:HUD_WIDTH], 'kill')
        elif room.defending:
            line(f'Room  {room.name} DEFEND!'[:HUD_WIDTH], 'hurt', curses.A_BOLD)
        else:
            line(f'Room  {room.name}  wave {game.room_wave + 1}'[:HUD_WIDTH], 'hurt')
        y += 1
        line('Perk  ' + PERK_TEXT[room.perk], 'kill' if room.claimed else 'dim')
        y += 1
        alive = len(game.alive_enemies())
        allies = sum(a.alive for a in game.allies)
        line(f'Foes {alive:2d}  Allies {allies:2d}')
        if game.reinforce_points:
            self.put(y, x + 20, f'reinf +{game.reinforce_timer:.1f}s', 'hurt', curses.A_BOLD)
        y += 1
        boss = game.commander()
        if boss:
            line('WARLD ' if boss.warlord else 'CMDR  ', 'commander')
            self.put(y, x + 6, f'[{bar(boss.hp, boss.max_hp, 18)}] {boss.hp:3d}', 'commander')
        elif room.captain and room.captain.alive:
            c = room.captain
            line('CAPT  ', 'kill')
            self.put(y, x + 6, f'[{bar(c.hp, c.max_hp, 18)}] {max(0, int(c.hp)):3d}', 'kill')
        elif not room.claimed:
            line('CMDR  none - clear the room!', 'kill')
        y += 1
        resists = '/'.join(TRAIT_WEAPON[t] for t in room.traits)
        if boss and boss.fleeing:
            line('      FLEEING - cut it down!', 'title', curses.A_BOLD)
        elif boss and boss.nemesis:
            line(f'{boss.nemesis.name} R{boss.nemesis.rank} resists {resists}'[:HUD_WIDTH], 'musou')
        elif room.traits and not room.claimed:
            line(f'{TRAIT_NAMES[room.traits[0]]}: resists {resists}'[:HUD_WIDTH], 'title')
        y += 1
        line(f'Army  {game.reserve} allies  {game.captains_spare} captains spare'[:HUD_WIDTH],
             'kill' if game.reserve else 'hurt')
        y += 1
        line('Boon  ' + ' '.join(f'{slot[0].upper()}:{STATUS_SHORT.get(getattr(game.boons.get(slot), "status", None), "---")}'
                                 for slot in ('light', 'finisher', 'musou'))
             + (f' +{len(game.upgrades)}' if game.upgrades else ''), 'musou' if game.boons else 'dim')
        y += 1

        line('-- Map ' + '-' * (HUD_WIDTH - 8), 'dim')
        y += 1
        y += self._minimap(game, x, y)

        line('-- Combat log ' + '-' * (HUD_WIDTH - 15), 'dim')
        y += 1
        for text, style in game.log:
            line(text[:HUD_WIDTH], style)
            y += 1
        y += 5 - len(game.log)

        line('-- Controls ' + '-' * (HUD_WIDTH - 13), 'dim')
        y += 1
        for text in ('WASD move  arrows aim  1-6 weapon',
                     'SPACE light H heavy M musou Q quit',
                     'a ally K captain  e/v/{C} foes'):
            line(text)
            y += 1

    def _clock(self, game, x, y):
        left = game.time_left
        if left is None:
            minutes, seconds = divmod(int(game.time), 60)
            self.put(y, x, f'{minutes:>5}:{seconds:02d}', 'dim')
            return
        minutes, seconds = divmod(int(math.ceil(left)), 60)
        style, extra = 'info', 0
        if left <= 30:
            style, extra = 'hurt', curses.A_BOLD | (curses.A_REVERSE if self.frame % 10 < 5 else 0)
        elif left <= 60:
            style = 'hp_mid'
        self.put(y, x, f'T-{minutes:>3}:{seconds:02d}', style, extra)

    @staticmethod
    def _threat(a):
        if not a.besieging:
            return f'ATTACK {a.timer:.0f}s'
        c = a.target.captain
        return f'CAPT {max(0, int(100 * c.hp / c.max_hp))}%'

    def _minimap(self, game, x, y):
        """Draws the board and returns how many rows it used."""
        targets = {a.target for a in game.assaults}
        if game.assaults:
            parts = [self._threat(a)
                     for a in sorted(game.assaults, key=lambda a: (not a.besieging, a.timer))]
            status, status_style = ' | '.join(parts), 'hurt'
        else:
            status, status_style = f'Held {game.held}/{game.chambers_total}', 'kill'
        legend = [('@ you  + camp  O yours', 'dim'), ('C hostile  ! attacked', 'dim'), (status, status_style)]
        blink = self.frame % 10 < 5
        m = game.mission
        cell = 3 if m.cols <= 3 else 2
        for gy in range(max(m.rows, len(legend))):
            if gy < len(legend):
                self.put(y + gy, x + m.cols * cell + 2, *legend[gy])
            if gy >= m.rows:
                continue
            for gx in range(m.cols):
                room = game.rooms[(gx, gy)]
                if room in targets and (blink or room is not game.room):
                    glyph, style, extra = '!', 'hurt', curses.A_REVERSE | curses.A_BOLD
                elif room is game.room:
                    glyph, style, extra = '@', 'player', curses.A_REVERSE
                elif (gx, gy) == game.home:
                    glyph, style, extra = '+', 'kill', 0
                elif room.claimed:
                    glyph, style, extra = 'O', 'kill', curses.A_BOLD
                else:
                    glyph, style, extra = 'C', 'hurt', curses.A_BOLD
                if cell == 3:
                    self.put(y + gy, x + gx * 3, '[', 'dim')
                    self.put(y + gy, x + gx * 3 + 2, ']', 'dim')
                self.put(y + gy, x + gx * cell + 1, glyph, style, extra)
        return max(m.rows, len(legend))

    @staticmethod
    def _offer_lines(title, offer, replaces, wrap):
        lines = [(f'*** {title} ***', 'title'), ('', 'info')]
        for i, option in enumerate(offer, start=1):
            lines.append((f'{i}  {option.name}', 'musou'))
            lines += [(f'   {text}', 'info') for text in textwrap.wrap(option.text, wrap)]
            replaced = replaces(option)
            if replaced:
                lines.append((f'   replaces {replaced.name}', 'hurt'))
            lines.append(('', 'info'))
        lines.append((f'Press 1-{len(offer)}', 'dim'))
        return lines

    def _box(self, lines, width, top, left, frame='musou'):
        self.put(top, left, '+' + '-' * (width - 2) + '+', frame)
        for i, (text, style) in enumerate(lines, start=1):
            self.put(top + i, left, '|', frame)
            self.put(top + i, left + 1, ' ' + text.ljust(width - 3), style, curses.A_BOLD if style != 'info' else 0)
            self.put(top + i, left + width - 1, '|', frame)
        self.put(top + len(lines) + 1, left, '+' + '-' * (width - 2) + '+', frame)

    def _boon_menu(self, game):
        width = min(game.width, 56)
        lines = self._offer_lines('CHOOSE A BOON', game.offer, game.replaces, width - 9)
        top = max(1, (game.height + 2 - len(lines) - 2) // 2)
        self._box(lines, width, top, max(1, (game.width + 2 - width) // 2))

    def _overlay(self, game):
        s = game.stats
        minutes, seconds = divmod(int(game.time), 60)
        won = game.state == 'victory'
        title = {'victory': '*** ALL CHAMBERS CLAIMED ***', 'timeout': "*** TIME'S UP ***"}.get(game.state,
                                                                                            '*** DEFEATED ***')
        limit = game.mission.time_limit
        limit_text = f' / {int(limit) // 60}:{int(limit) % 60:02d}' if limit else ''
        lines = [
            title,
            '',
            f'Board           {game.mission.cols}x{game.mission.rows}',
            f'Time            {minutes}:{seconds:02d}{limit_text}',
            f'Chambers held   {game.held:>3}/{game.chambers_total}',
            f'Chambers lost   {s.rooms_lost:>6}',
            f'Assaults held   {s.assaults_repelled:>6}',
            f'Enemies defeated {s.defeated:>5}',
            f'  by allies     {s.ally_kills:>6}',
            f'Allies lost     {s.allies_lost:>6}',
            f'Captains lost   {s.captains_lost:>6}',
            f'  veterans      {s.veterans:>6}',
            f'  commanders    {s.commanders:>6}',
            f'Attacks used    {s.attacks:>6}',
            f'Total hits      {s.hits:>6}',
            f'Best attack     {s.best_hits:>3} hits',
            f'Damage dealt    {s.damage_dealt:>6}',
            f'Damage taken    {s.damage_taken:>6}',
            f'Musou attacks   {s.musou_used:>6}',
            f'Backstabs       {s.backstabs:>6}',
            f'Critical hits   {s.crits:>6}',
            f'Shatters        {s.shatters:>6}',
            f'Status kills    {s.status_kills:>6}',
            f'Fled / avenged  {s.escaped:>3} / {s.nemeses_slain}',
            '',
            self.footer,
        ]
        width = max(len(l) for l in lines) + 4
        top = max(1, (game.height + 2 - len(lines) - 2) // 2)
        left = max(1, (game.width + 2 - width) // 2)
        style = 'kill' if won else 'hurt'
        self.put(top, left, '+' + '-' * (width - 2) + '+', style)
        for i, text in enumerate(lines, start=1):
            self.put(top + i, left, '| ' + text.ljust(width - 4) + ' |', style if i == 1 else 'info',
                     curses.A_BOLD if i == 1 else 0)
        self.put(top + len(lines) + 1, left, '+' + '-' * (width - 2) + '+', style)

    # -------------------------------------------------------------------- run

    def draw_run(self, run):
        self.frame += 1
        self.scr.erase()
        rows, cols = self.scr.getmaxyx()
        if cols < MIN_COLS or rows < MIN_ROWS:
            self.put(0, 0, f'Terminal too small: need {MIN_COLS}x{MIN_ROWS}, have {cols}x{rows}')
        else:
            self._run_map(run)
            self._run_panel(run, RUN_MAP_WIDTH + 3)
            if run.state == 'reward':
                lines = self._offer_lines(run.reward_title.upper(), run.offer, run.replaces, 47)
                self._box(lines, 56, max(1, (rows - len(lines) - 2) // 2), max(0, (min(cols, 90) - 56) // 2))
            elif run.state in ('won', 'lost'):
                self._run_end(run, rows, cols)
        self.scr.noutrefresh()
        curses.doupdate()

    @staticmethod
    def _node_position(node, floor_size):
        x = RUN_MAP_WIDTH // 2 + round((node.index - (floor_size - 1) / 2) * RUN_NODE_SPACING)
        return x, 2 + (RUN_FLOORS - 1 - node.floor) * RUN_FLOOR_GAP

    def _run_map(self, run):
        floor = min(run.floor + (run.state == 'map'), RUN_FLOORS)
        self.put(0, 1, f'THE FORTRESS ROAD - floor {floor}/{RUN_FLOORS}', 'title')
        positions = {n: self._node_position(n, len(floor)) for floor in run.floors for n in floor}
        taken = set(run.path)
        for node, (x, y) in positions.items():
            for child in node.children:
                cx, cy = positions[child]
                on_path = node in taken and child in taken
                for step in range(1, RUN_FLOOR_GAP):
                    t = step / RUN_FLOOR_GAP
                    glyph = '|' if cx == x else '/' if cx > x else '\\'
                    self.put(round(y + (cy - y) * t), 1 + round(x + (cx - x) * t), glyph,
                             'kill' if on_path else 'dim', curses.A_BOLD if on_path else 0)
        choices = run.choices() if run.state == 'map' else []
        here = run.path[-1] if run.path else None
        for node, (x, y) in positions.items():
            if node is here:
                self.put(y, 1 + x, '@', 'player', curses.A_REVERSE)
            elif node in taken:
                self.put(y, 1 + x, node.glyph, 'kill', curses.A_BOLD)
            elif node in choices:
                self.put(y, x, str(choices.index(node) + 1), 'title', curses.A_BOLD)
                self.put(y, 1 + x, node.glyph, 'musou', curses.A_REVERSE | curses.A_BOLD)
            else:
                self.put(y, 1 + x, node.glyph, 'hurt' if node.kind == 'boss' else 'dim')

    def _run_panel(self, run, x):
        y = 0
        line = lambda text, style='info', extra=0: self.put(y, x, text[:HUD_WIDTH], style, extra)
        line('RUN', 'title')
        y += 1
        hp_style = 'hp_ok' if run.hp > 50 else 'hp_mid' if run.hp > 25 else 'hp_low'
        line('HP    ')
        self.put(y, x + 6, f'[{bar(run.hp, PLAYER_HP, 18)}] {run.hp:3d}', hp_style)
        y += 1
        line('Boon  ' + ' '.join(f'{slot[0].upper()}:{STATUS_SHORT.get(getattr(run.boons.get(slot), "status", None), "---")}'
                                 for slot in ('light', 'finisher', 'musou'))
             + (f' +{len(run.upgrades)}' if run.upgrades else ''), 'musou' if run.boons else 'dim')
        y += 1
        line(f'Army  {run.allies} allies  {run.captains} captains', 'kill' if run.allies else 'hurt')
        y += 2
        if run.state == 'map':
            line('-- Choose your next fight ' + '-' * (HUD_WIDTH - 27), 'dim')
            y += 1
            for i, node in enumerate(run.choices(), start=1):
                fight, reward = run.summary(node)
                line(f'{i} {node.name}', 'title')
                y += 1
                line(f'  {fight}')
                y += 1
                line(f'  {reward}', 'kill')
                y += 1
        if run.nemeses:
            y += 1
            line('-- Nemeses ' + '-' * (HUD_WIDTH - 12), 'dim')
            y += 1
            for n in sorted(run.nemeses, key=lambda n: -n.rank)[:3]:
                line(f'{n.name} R{n.rank}  fled {n.origin}', 'hurt')
                y += 1
            if len(run.nemeses) > 3:
                line(f'+{len(run.nemeses) - 3} more at large', 'dim')
                y += 1
        y = max(y + 1, 18)
        line('-- Legend ' + '-' * (HUD_WIDTH - 11), 'dim')
        y += 1
        line('B battle  E elite  R rest  W boss', 'dim')
        y += 1
        line('@ you   1-4 choose   Q quit', 'dim')

    def _run_end(self, run, rows, cols):
        s = run.stats
        minutes, seconds = divmod(int(s.time), 60)
        won = run.state == 'won'
        lines = [
            ('*** THE WARLORD FALLS: RUN WON ***' if won else '*** RUN OVER ***', 'kill' if won else 'hurt'),
            ('', 'info'),
            (f'Floor reached   {run.floor}/{RUN_FLOORS}', 'info'),
            (f'Missions        {s.missions}', 'info'),
            (f'Battle time     {minutes}:{seconds:02d}', 'info'),
            (f'Enemies beaten  {s.defeated}', 'info'),
            (f'Damage taken    {s.damage_taken}', 'info'),
            (f'Boons           {len(run.boons) + len(run.upgrades)}', 'info'),
            ('', 'info'),
            ('R new run    Q quit', 'dim'),
        ]
        if not won and run.lost_to:
            lines.insert(2, (f'Fell in a {run.lost_to.name.lower()} on floor {run.lost_to.floor + 1}', 'hurt'))
        width = 40
        self._box(lines, width, max(1, (rows - len(lines) - 2) // 2), max(0, (min(cols, 90) - width) // 2),
                  'kill' if won else 'hurt')
