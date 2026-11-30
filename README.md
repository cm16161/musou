# Musou combat prototype

A terminal top-down action sandbox: one powerful warrior storming a fortress
of chambers, each held by a garrison and its Commander.

## Claiming chambers

The fortress is a 3x3 grid of chambers. You start in the empty **Camp** in the
middle; the other 8 chambers are hostile. The minimap on the HUD shows where
you are (`@`), hostile chambers (`C`) and claimed ones (`O`).

1. Walk through a doorway (the `^ v < >` gaps in the walls; red ones lead to
   hostile chambers) to enter the next chamber.
2. The doors slam shut (`=`) and the garrison of 29 soldiers plus a Commander
   attacks from the far side.
3. While the Commander lives, reinforcements keep coming: whenever 15 or fewer
   remain, a wave is announced (blinking `!` at the edge, banner on the bottom
   border) and arrives 2.5s later to bring the room back to 30. Each arrival
   restores 20 HP ("second wind").
4. Kill the Commander and reinforcements stop. Defeat the remaining soldiers
   and the chamber is **claimed**: the doors open and you recover 40 HP.
5. Each claimed chamber makes the next garrison and boss tougher, with one more
   Veteran. Claim all 8 to win. The run ends if you fall.

## Weapons and combos

Press 1-4 to switch weapons. A switch during an attack takes effect once the
attack finishes, and it resets the combo.

Every weapon has a 3-hit light chain (Space, Space, Space). Pressing H ends the
chain with a **finisher** that depends on how many lights came before it, so
there are four heavies per weapon: C1 = H, C2 = Space H, C3 = Space Space H,
C4 = Space Space Space H. The combo stays open for about half a second after
each light, and the HUD line `H >` shows which finisher H will do right now.

| | Sword | Spear | Axe | Bow |
|---|---|---|---|---|
| Lights | 3 arc slashes, each wider | Thrust, Thrust, Lunge: thin lines with the longest melee reach (anything touching you is also hit); the Lunge carries you forward | Chop, Cleave, Overhead: slow but heavy hits with big knockback that interrupt Veterans | Shot, Shot, Spread: arrows fly across the room and stop at the first enemy |
| C1: H | Heavy: wide, long arc | Skewer: long, thick thrust | Earthshaker: slam all around you after a long wind-up | Power Shot: a drawn arrow that pierces everything in its path |
| C2: Space H | Rising Gale: burst all around you | Sweep: a 320-degree swing | Cyclone: spin 3 times | Backstep Shot: leap back 6 and fire 5 arrows in a fan |
| C3: Space Space H | Dash Strike: dash 7 forward, hitting everything along the way | Flurry: 6 rapid thrusts | Axe Throw: a piercing thrown axe | Rapid Fire: 6 quick pairs of arrows |
| C4: Space x3, H | Whirlwind: spin 4 times | Pole Vault: vault 8 forward and slam on landing | Fissure: a long, wide shockwave down the aim line | Scatter Volley: 9 piercing arrows in a cone |
| Musou: M | Thousand Cuts: 5 dash-slashes, each toward wherever you aim at that moment, then a burst around you | Dragon Charge: charge across the room in a wide band, then charge again in your new aim direction | Earthsplitter: 8 fissures in a star around you, twice | Arrow Storm: 4 rings of 16 piercing arrows, each rotated to form a spiral |

The Sword and Axe clear crowds most easily. The Spear rewards lining enemies
up. The Bow is weak up close, so keep moving: Backstep Shot (C2) helps you
escape.

You are invulnerable for the whole of a Musou. The Sword and Spear Musous go
wherever you aim, so steer them into the crowd. The Axe and Bow Musous cover
every direction.

## Enemies

| Enemy | Glyph | Notes |
|---|---|---|
| Infantry | `e` | Weak, fast, numerous. A light combo plus a heavy kills one. |
| Veteran | `v` | About 2x HP, hits for 6, slower 0.7s wind-up (`V`). Armoured: light attacks damage it but barely push it and **cannot interrupt its swing** ("ARMOR" pops up). Heavy and Musou stagger it. Three in a chamber's starting garrison plus one per chamber already claimed; reinforcements are more likely to be Veterans as you progress (10% rising to 35%). |
| Commander | `{C}` | One per chamber, with an HP bar on the HUD. While it lives, reinforcements keep arriving. Heavies barely move it and only Musou staggers it. Its slam is telegraphed by a pulsing red ring that fills in over 0.9s; step outside the ring to avoid 14 damage. Killing it gives +50% Musou meter and +25 HP. |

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
| Arrow keys | Aim (tap two together for diagonals, e.g. Up+Right = up-right) |
| 1 2 3 4 | Switch weapon: Sword, Spear, Axe, Bow |
| Space | Light attack; press up to 3 times in a row for a combo |
| H | Heavy attack; after 1-3 lights, a combo finisher instead |
| M | Musou attack (needs a full meter) |
| R | Restart after victory or defeat |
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
| `v` bold | Veteran |
| `{C}` magenta | Commander (inverted while winding up a slam) |
| red `.` ring | Commander slam danger zone |
| `E` / `V` yellow | Winding up an attack, so knock it away or step back |
| `%` | Infantry tumbling from knockback |
| `e` magenta | Infantry recovering from stagger |
| `X` | Defeated |
| `!` blinking at the edge | Reinforcements about to arrive |
| `*` | Attack area (yellow = light, red = heavy, cyan = Musou) |
| `- \| / \` away from `@` | Spear thrust, or an arrow in flight |
| dim red `.` around `@` | Your heavy attack winding up |

## Layout

- `musou/game.py`: simulation (player, weapons, arrows, enemies, combat log, stats). No curses here; all tuning constants are at the top.
- `musou/input.py`: key handling, held-key emulation and diagonal chords.
- `musou/render.py`: curses battlefield, HUD and end screens.
- `musou/__main__.py`: fixed 30 FPS loop.
- `tests/test_game.py`: headless tests covering the acceptance criteria.
