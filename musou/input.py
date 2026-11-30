"""Keyboard handling.

Terminals only report key presses (plus auto-repeat), never releases, so a
movement key counts as held while its presses keep arriving. While several
keys are physically held, the terminal only repeats the most recent one;
CHORD_WINDOW lets a perpendicular key pressed around the time that repeat
run started keep contributing, which is what makes held diagonals work.
"""

import curses

MOVE_KEYS = {'w': (0, -1), 'a': (-1, 0), 's': (0, 1), 'd': (1, 0)}
AIM_KEYS = {'i': (0, -1), 'j': (-1, 0), 'k': (0, 1), 'l': (1, 0)}
ARROW_AIM = {curses.KEY_UP: 'i', curses.KEY_LEFT: 'j', curses.KEY_DOWN: 'k', curses.KEY_RIGHT: 'l'}
ACTIONS = {' ': 'light', 'h': 'heavy', 'm': 'musou', 'q': 'quit', 'r': 'restart'}

HOLD_WINDOW = 0.14
RUN_GAP = 0.8
CHORD_WINDOW = 0.3
AIM_CHORD_WINDOW = 0.25
AIM_REPEAT_WINDOW = 0.7


def _perpendicular(a, b):
    return a[0] * b[0] + a[1] * b[1] == 0


class InputHandler:
    def __init__(self):
        self.move_last = {}
        self.move_run_start = {}
        self.aim_last = {}
        self.last_aim_key = None
        self.aim = (1, 0)

    def feed(self, key, now):
        """Process one key code. Returns a list of (action, value) tuples."""
        if key in ARROW_AIM:
            name = ARROW_AIM[key]
        elif 0 <= key < 256:
            name = chr(key).lower()
        else:
            return []

        if name in MOVE_KEYS:
            if now - self.move_last.get(name, -10.0) > RUN_GAP:
                self.move_run_start[name] = now
            self.move_last[name] = now
            return []
        if name in AIM_KEYS:
            new_aim = self._aim(name, now)
            if new_aim != self.aim:
                self.aim = new_aim
                return [('aim', new_aim)]
            return []
        if name in ACTIONS:
            return [(ACTIONS[name], None)]
        return []

    def _aim(self, name, now):
        vec = AIM_KEYS[name]
        repeating = self.last_aim_key == name and now - self.aim_last.get(name, -10.0) < AIM_REPEAT_WINDOW
        self.aim_last[name] = now
        self.last_aim_key = name
        is_diagonal = self.aim[0] != 0 and self.aim[1] != 0
        if repeating and is_diagonal and (self.aim[0] == vec[0] or self.aim[1] == vec[1]):
            return self.aim
        for other, t in self.aim_last.items():
            ovec = AIM_KEYS[other]
            if other != name and now - t < AIM_CHORD_WINDOW and _perpendicular(vec, ovec):
                return (vec[0] + ovec[0], vec[1] + ovec[1])
        return vec

    def move_vector(self, now):
        active = {k for k, t in self.move_last.items() if now - t < HOLD_WINDOW}
        for held in list(active):
            start = self.move_run_start.get(held, now)
            for other, t in self.move_last.items():
                if other not in active and _perpendicular(MOVE_KEYS[held], MOVE_KEYS[other]) \
                        and abs(t - start) <= CHORD_WINDOW:
                    active.add(other)
        dx = sum(MOVE_KEYS[k][0] for k in active)
        dy = sum(MOVE_KEYS[k][1] for k in active)
        return (max(-1, min(1, dx)), max(-1, min(1, dy)))
