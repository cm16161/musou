# Musou combat prototype

A terminal top-down action sandbox: one powerful warrior against endless waves
of infantry. The battle opens with 30 soldiers; whenever 15 or fewer remain,
reinforcements are announced (blinking `!` on the field edge, banner on the
bottom border) and arrive 2.5s later to bring the field back to 30. Each wave
is slightly tougher and faster, capped at wave 10, and each arrival restores
20 HP ("second wind"). The run ends when you fall.

## Run

```
python3 -m musou
```

Python 3.8+ with the standard library only. On Windows, first run `pip install windows-curses`.
The terminal needs at least 67x14; 100x28 or larger is best.

Run the tests (headless simulation checks):

```
python3 -m unittest discover tests
```

## Controls

| Key | Action |
|---|---|
| W A S D | Move (hold two for diagonals) |
| I J K L / arrow keys | Aim (tap two together for diagonals, e.g. I+L = up-right) |
| Space | Light attack; press again quickly for the Combo 2 finisher |
| H | Heavy attack (short wind-up, long reach, big knockback) |
| M | Musou attack (needs a full meter) |
| R | Restart after defeat |
| Q | Quit |

Terminals only send key presses and auto-repeat, not key releases. Movement
therefore follows your keyboard's repeat: a tap nudges you, and a hold has a
short pause before continuous movement starts. Lowering the OS key-repeat delay
makes movement feel smoother.

## Reading the battlefield

| Glyph | Meaning |
|---|---|
| `@` | You (flashes red when hit, inverted during Musou invulnerability) |
| `- \| / \` next to `@` | Current aim direction |
| `e` red | Infantry |
| `E` yellow | Infantry winding up an attack, so knock it away or step back |
| `%` | Infantry tumbling from knockback |
| `e` magenta | Infantry recovering from stagger |
| `X` | Defeated |
| `!` blinking at the edge | Reinforcements about to arrive |
| `*` | Attack area (yellow = light, red = heavy, cyan = Musou) |

## Layout

- `musou/game.py`: simulation (player, enemies, attacks, combat log, stats). No curses here; all tuning constants are at the top.
- `musou/input.py`: key handling, held-key emulation and diagonal chords.
- `musou/render.py`: curses battlefield, HUD and end screens.
- `musou/__main__.py`: fixed 30 FPS loop.
- `tests/test_game.py`: headless tests covering the acceptance criteria.
