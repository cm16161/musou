# Musou combat prototype

A terminal top-down action sandbox: one powerful warrior storming a fortress
of chambers, each held by a garrison and its Commander.

## Godot build

`godot/` is a Godot 4.4 port of the whole prototype (run map, missions,
weapons, boons, allies, counterattacks) with pixel-art sprites in place of
glyphs. The rules below apply to both builds.

```
godot --path godot                                   # a run
godot --path godot -- --single --board 3x2 --time 5  # one mission; same options as below
godot --headless --path godot --script res://tests/test_sim.gd   # simulation checks
```

Open `godot/project.godot` in the editor once first, so it imports the sprites.

What differs from the terminal build:

- Keys are read as held, so movement is smooth and diagonals work by holding
  two keys (movement and aim alike). Esc quits; Q no longer does.
- Map nodes and reward cards can also be chosen with a mouse click.
- The simulation runs at 60 ticks a second instead of 30.

Layout:

- `godot/scripts/defs.gd`: tuning constants, attacks, weapons, boons, enemy types.
- `godot/scripts/game.gd`: the mission simulation (port of `musou/game.py`).
- `godot/scripts/run.gd`: the run map and rewards (port of `musou/run.py`).
- `godot/scripts/main.gd`: input, field and HUD drawing, menus.
- `godot/tools/make_sprites.py`: draws every sprite from a text grid into
  `godot/assets/sprites/` (`python3 godot/tools/make_sprites.py`, needs Pillow).

## The run

`python3 -m musou` starts a run: a Slay the Spire style road of missions from
a first battle to a boss. You pick a starting boon, then climb six floors,
choosing each next stop from the nodes your current one links to (press the
number shown beside it). Paths branch but never cross.

| Node | What it is | Reward |
|---|---|---|
| `B` Battle | A small fortress (2x2, 3x2, 2x3, 4x1 or 5x1), 14 + floor soldiers per chamber, 5 minutes | A boon, favouring the status shown on the node |
| `E` Elite | A 3x2 or 2x3 fortress, 18 + floor per chamber, 50% more Veterans, 6 minutes | A boon as above, plus a captain |
| `R` Rest | No fight | Recover 40 HP, or recruit 8 allies and a captain |
| `W` Boss | The full 3x3 fortress, 20 per chamber, 12 minutes; the chamber farthest from the Camp is held by a **Warlord** (`{W}`), a Commander with 3x HP that falls back from chamber to chamber (see [Fleeing Commanders](#fleeing-commanders)) | Win the run |

Floor 1 is all battles, floor 3 always has a rest, and the floor before the
boss is all rest stops. The panel beside the map describes each node you can
choose.

Your HP, boons and army carry from mission to mission. Nothing heals you
during a mission, allies and captains you lose stay lost, and survivors
(including captains still holding chambers) rejoin the army when you win.
Losing a mission ends the run. Within a run, boons come only from the
starting choice and mission rewards, not from claiming chambers.

When a mission ends, press R to continue the run (or to see the summary after
a defeat).

## The fortress

The fortress is a grid of chambers, 3x3 by default (see [Run](#run) for other
sizes). You start in the **Camp** in the middle; every other chamber is
hostile. Claim them all at once to win. The mission ends if you fall or, on a
timed mission, when the clock runs out.

Each run deals the perks out afresh, and chambers are named after where they
lie and what they hold (for example *North-East Tower*, or *Far West Gate* two
rooms out). On a board with fewer chambers than perks you get a different
subset each run; on a bigger one every perk appears before any repeats.

The minimap on the HUD shows where you are (`@`), hostile chambers (`C`), your
chambers (`O`) and a chamber under threat (`!`, blinking).

### Storming a chamber

1. Walk through a doorway (the `^ v < >` gaps in the walls) to enter the next
   chamber. Red doorways lead to hostile chambers, green ones to yours. Doors
   never lock: you can retreat at any time.
2. The garrison (29 soldiers plus a Commander at the default size) attacks from
   the far side.
3. While the Commander lives, reinforcements keep coming: whenever half or fewer
   remain, a wave is announced (blinking `!` at the edge, banner on the bottom
   border) and arrives 2.5s later to bring the room back to full strength.
4. Kill the Commander, or make it flee (see [Nemeses](#nemeses)), and
   reinforcements stop. Defeat the remaining soldiers and the chamber is
   **claimed**: you gain its perk.

Nothing heals you during a mission: not claiming a chamber, not reinforcement
waves, not killing a Commander. Your HP has to last the whole fortress.
5. Each chamber you hold makes the next garrison and boss tougher, with one
   more Veteran.

If you retreat, the garrison stays where it is. The survivors, Commander
included, regain 1.5% of their HP per second while you are away. While the
Commander lives, the garrison also brings back one fallen soldier every 4s you
are gone, up to full strength, so a detour costs you part of the fight you left.
When you come back they have fallen back from the doorway you enter by.

### Your army

You have a fixed army for the whole mission: 24 allied soldiers and 4 captains
by default (`--allies`, `--captains`). The HUD's `Army` line shows how many
are spare. The dead are never replaced; survivors go back into reserve.

**Allies.** While you fight in a hostile chamber, every claimed chamber next
door sends a squad of 3 allies (`a`) from the reserve through its doorway, 2s
after you enter and then every 12s, keeping up to one squad per supporting
doorway in the room. Allies attack the nearest soldier but leave the Commander
to you, and soldiers fight back against whichever is nearer, you or an ally.
Taking chambers that border the one you are attacking means more help. When
you leave a chamber, its surviving allies return to the reserve.

**Captains.** Every chamber you claim (not the Camp) gets an allied captain
(`K`, bold green) if one is spare; otherwise the log says so, and a captain
takes it the next time you walk in with one to spare. A captain is a little
tougher than a Veteran (200 HP, hits for 11 and staggers what it hits) but well
short of a Commander. It stays in its chamber and keeps its wounds between your
visits; the HUD shows its HP while you are there. Captains do not count
towards the ally squads sent from next door.

**A chamber is held while its captain or you are in it.** With neither, it is
captured.

### Counterattacks

About 45s after you first hold a chamber, and every 40-60s after that, a
hostile chamber whose Commander is alive marches on one of your chambers next
door. Up to two attacks can be under way at once, each from a different
chamber against a different target. The log names both chambers, each target
blinks `!` on the minimap and the minimap status counts down (`ATTACK 14s`).

When the countdown ends, the assault force (18 strong at the default garrison
size) arrives:

- **If you are there**, it comes in through the doorway it is attacking from,
  and you and the captain fight it together. Defeat it to hold the chamber.
  If the captain dies, you still hold the chamber for as long as you stay.
  Walking out mid-fight loses the chamber: a surviving captain withdraws to
  the reserve, and every ally there falls back to the nearest chamber you hold
  (back into the reserve).
- **If you are elsewhere**, the captain holds the chamber alone, losing 1 HP
  per second for every soldier in the assault force (`CAPT 60%`). Get there
  before it dies and you fight the force together. A chamber with no captain
  falls the moment the assault arrives.
- **Kill the marching Commander** before the countdown ends to call the attack
  off.

A fallen chamber's new garrison has no Commander, so retaking it has no
reinforcement waves.

On a timed mission shorter than 10 minutes, the first attack, the gap between
attacks and the warning all shrink with the time limit, down to half. The
warning never drops below 12s. On a 5-minute mission the first attack comes
about 22s after you first hold a chamber, then every 20-30s, with 12s warning.

The Camp is never attacked.

### Perks

Every chamber gives a perk while you hold it, so the order you take them in
matters. The HUD shows the current chamber's perk.

| Chamber | Perk |
|---|---|
| Gate | Reinforcement waves in hostile chambers next door are half size |
| Barracks | Every allied squad is 2 larger (each Barracks adds 2) |
| Armory | Veterans in chambers next door lose their armour: light attacks interrupt them |
| Keep | Commanders in chambers next door take 50% more damage |
| Tower | Counterattacks are announced 10s earlier |
| Fort | Your chambers next to the Fort are never attacked |

## Weapons and combos

Press 1-6 to switch weapons. A switch during an attack takes effect once the
attack finishes, and it resets the combo.

Every weapon has a 3-hit light chain (Space, Space, Space). Pressing H ends the
chain with a **finisher** that depends on how many lights came before it, so
there are four heavies per weapon: C1 = H, C2 = Space H, C3 = Space Space H,
C4 = Space Space Space H. The combo stays open for about half a second after
each light, and the HUD line `H >` shows which finisher H will do right now.

| | Sword | Spear | Axe | Bow |
|---|---|---|---|---|
| Lights | 3 arc slashes, each wider | Thrust, Thrust, Lunge: fast, narrow lines with the longest melee reach (anything touching you is also hit); the Lunge carries you forward | Chop, Cleave, Overhead: slow but heavy hits with big knockback that interrupt Veterans | Shot, Shot, Spread: piercing arrows that fly across the room and push enemies back; Spread fires 5 |
| C1: H | Heavy: wide, long arc | Skewer: long, thick, hard-hitting thrust | Earthshaker: slam all around you after a long wind-up | Power Shot: a wide, drawn bolt that pierces everything in its path |
| C2: Space H | Rising Gale: burst all around you | Sweep: a 320-degree swing | Cyclone: spin 3 times | Backstep Shot: leap back 6 and fire 5 arrows in a fan |
| C3: Space Space H | Dash Strike: dash 7 forward, hitting everything along the way | Flurry: 6 rapid thrusts | Axe Throw: a piercing thrown axe | Rapid Fire: 6 quick pairs of arrows |
| C4: Space x3, H | Whirlwind: spin 4 times | Pole Vault: vault 5 forward and slam a wide area on landing | Fissure: a long, wide shockwave down the aim line | Scatter Volley: 9 piercing arrows in a cone |
| Musou: M | Thousand Cuts: 5 dash-slashes, each toward wherever you aim at that moment, then a burst around you | Dragon Charge: charge across the room in a wide band, then charge again in your new aim direction | Earthsplitter: 8 fissures in a star around you, twice | Arrow Storm: 4 rings of 16 piercing arrows, each rotated to form a spiral |

| | Daggers | Magic |
|---|---|---|
| Lights | Twin Slash, Twin Slash, Cross Cut: short, quick arcs that each cut twice; you keep most of your speed while attacking. Too light to interrupt a Veteran | Firebolt, Firebolt, Fireball: piercing bolts, then a fireball that bursts about 6 cells ahead of you |
| C1: H | Ambush: blink behind the nearest enemy you are aiming at (within 12) and stab it in the back | Meteor: after a long wind-up (its landing zone is shown), a heavy blast 12 cells ahead |
| C2: Space H | Blade Dance: 5 quick spinning cuts around you | Frost Nova: a burst around you that freezes Veterans (long stagger), though not the Commander |
| C3: Space Space H | Fan of Knives: 7 knives in a cone | Chain Lightning: 3 bolts down a long, narrow line |
| C4: Space x3, H | Eviscerate: 6 rapid stabs, then a hard-hitting slash | Blizzard: 6 pulses of frost on an area 10 cells ahead |
| Musou: M | Shadow Storm: a whirling storm you steer through the room for 12 pulses, ending in a wide burst | Cataclysm: 3 rings of 6 meteors 11 cells out, each ring rotated to form a spiral, then a huge blast around you |

The Sword and Axe clear crowds most easily. The Spear rewards lining enemies
up. The Bow is weak up close, so keep moving: Backstep Shot (C2) helps you
escape. The Daggers are the fastest and most mobile, but their lights cannot
interrupt a Veteran from the front.

**Backstab (Daggers).** Enemies turn towards whoever they are fighting, but not
instantly. A Dagger hit that lands in an enemy's back (within 60 degrees of
directly behind) deals double damage and ignores Veteran armour, so any hit
interrupts. A Commander takes the double damage but is still only staggered by
Musou. Get behind enemies with Ambush (C1), by catching them while they fight
your allies, or by passing them faster than they can turn. Fan of Knives
counts by the knife's direction of flight. Magic strikes at a distance: most spells land ahead of you
rather than around you, so keep the crowd at range and use Frost Nova (C2)
when it closes in.

You are invulnerable for the whole of a Musou. The Sword and Spear Musous go
wherever you aim, so steer them into the crowd, and so does the Daggers'
Shadow Storm. The Axe, Bow and Magic Musous cover every direction.

## Boons and statuses

In a run, boons come from the starting choice and mission rewards (see
[The run](#the-run)). In a single mission (`--single`), the mission opens with
a choice of 3 boons, and each chamber you claim offers another (not repelling
an assault, and not the final claim). The game and the mission timer pause
while you choose; press 1-3. `--no-boons` turns this off.

**Status boons** give one kind of attack a status. There are three slots,
**Lights**, **Finishers** and **Musou**, and a slot holds one status: taking
another for a filled slot replaces it (the offer says so).

The Finishers slot is expensive but powerful: only the **C3 and C4**
finishers apply it (C1 and C2 never do), and they apply a **double dose**:
twice the Burn duration, 2 Chill stacks, twice the Shock arcs, 2 Poison stacks
or twice the root time. Every hit of a multi-hit finisher gets the full dose.

| Status | Effect |
|---|---|
| Burn | 3 damage every 0.5s for 4s. When a burning enemy dies, everyone within 4 catches fire |
| Chill | Each hit adds a stack (up to 3) for 3s; each stack slows movement, wind-ups and cooldowns by 20%. At 3 stacks the enemy freezes for 1.5s (a Commander is only slowed). A finisher or Musou hit on a chilled enemy **shatters** it: +50% of that hit's damage per stack, consuming the Chill |
| Shock | Arcs jump from the enemy hit to the 2 nearest enemies within 6, for 12 damage each and a brief stagger. Each enemy sends out at most one set of arcs per attack, so tight formations conduct best |
| Poison | Each hit adds a stack (up to 5); every 0.5s it deals 1 damage per stack. It lasts 5s, refreshed by each new stack. It does not spread, so it is best against Commanders and Veterans |
| Nature | Roots the enemy for 1.5s: it cannot move (it still swings if you are in reach) and your hits deal it 25% more damage. Roots break up formations |

**Upgrades** are offered once you apply their status:

| Boon | Needs | Effect |
|---|---|---|
| Wildfire | Burn | Burn lasts 6s and spreads to everyone within 6.5 |
| Deep Freeze | Chill | Freezes at 2 stacks, for 2.5s |
| Conductor | Shock | Arcs reach 4 enemies within 8 |
| Thunderfrost (duo) | Chill + Shock | Shattering an enemy sends out shock arcs |
| Overload (duo) | Burn + Shock | An arc that hits a burning enemy puts out the fire in a 20-damage explosion around it |
| Virulence | Poison | Poison stacks up to 10 |
| Deep Roots | Nature | Roots last 2.5s and rooted enemies take 50% more damage |
| Blight (duo) | Poison + Nature | Poison ticks twice as fast on rooted enemies |
| Plague (duo) | Burn + Poison | A burning enemy that dies passes its poison on with the fire |
| Keen Eye | nothing | +10% critical hit chance |

**Critical hits.** Every direct hit you land (not status damage) has a 5%
chance to deal double damage, shown by a `CRIT!` popup. Keen Eye raises it.

When a duo is available it is always one of the three offered. The HUD's
`Boon` line shows each slot's status (`L:Brn F:Chl M:---`) and the number of
upgrades held.

## Enemies

Soldiers fight as squads rather than a mob:

- **Line** squads (two per garrison) form a shield wall about 7 cells away,
  facing you.
- **Flank** squads swing round to your sides, so backing away from the line
  does not get you clear. With your back to a wall they wrap only as far as the
  walls allow.
- The **guard** squad rings the Commander and only joins in when you get within
  9 cells of it.
- Only 4 soldiers at a time break formation to attack you (drawn **bold**).
  Each strikes once, then returns to its place and the next steps up.
  Soldiers in formation still strike if you walk into reach.
- Formations give ground slowly, so charging a line crashes into it.
- A squad cut down to 40% breaks and falls back to guard the Commander. When
  the Commander dies, its guards surround you instead.
- The Commander holds its post until you come within 12 cells, hurt it, or
  break every squad but its guard. Reinforcements keep coming while it lives,
  so push through to it.
- Reinforcements rebuild the battle line first, then the flanks, then surround
  you. Soldiers break formation to fight allies that come within 5 cells.

| Enemy | Glyph | Notes |
|---|---|---|
| Infantry | `e` | Weak, fast, numerous. A light combo plus a heavy kills one. |
| Veteran | `v` | About 3x HP, hits for 9 (3x an Infantry), slower 0.7s wind-up (`V`). Armoured: light attacks damage it but barely push it and **cannot interrupt its swing** ("ARMOR" pops up). Heavy and Musou stagger it (as does anything, with the Armory held next door). Six in a chamber's starting garrison plus one per chamber you hold (scaled down with smaller garrisons); reinforcements are more likely to be Veterans as you progress (20% rising to 50%). |
| Commander | `{C}` | One per chamber, with an HP bar on the HUD. While it lives, reinforcements keep arriving. Heavies barely move it and only Musou staggers it. Its slam is telegraphed by a pulsing red ring that fills in over 0.9s; step outside the ring to avoid 14 damage. Killing it gives +50% Musou meter. Badly hurt, it may flee (`{C}` blinks yellow). |

## Weaknesses and Nemeses

### Weapon weaknesses

Every weapon has one trait that blunts it. A foe with that trait takes half
damage from the weapon and is never staggered by it (`RESISTED` pops up).
Other weapons hit it as normal, so switch.

| Trait | Counters | Notes |
|---|---|---|
| Plated | Sword | |
| Parrying | Spear | |
| Nimble | Axe | |
| Shielded | Bow | Only arrows that strike its front; shoot it in the back |
| Watchful | Daggers | Also cannot be backstabbed |
| Warded | Magic | |

Three chambers in four drill against one weapon: their Commander and every
Veteran (reinforcements and counterattacks included) carry that chamber's
trait. Infantry never do. The log names the trait as you storm the chamber,
and the HUD line under the Commander's HP keeps it in view.

Status damage (burn, poison, shock and so on) is never resisted.

### Fleeing Commanders

A Commander brought below 30% HP may break and run (30% chance) for a doorway,
preferring one to a hostile chamber, the farthest from you. The HUD shows
`FLEEING`. Cut it down before it reaches the doorway, or it escapes. Either way
the chamber's reinforcements stop, so a Commander that flees is beaten for this
fight, but it is not dead. Leaving the chamber while it runs lets it go.

**The Warlord** retreats rather than flees: at 60% and again at 30% HP it falls
back through a doorway to a hostile chamber next door, keeping its wounds, and
takes command there. With no hostile chamber next door it stands its ground.
The Warlord's chamber always drills against your most-used weapon.

### Nemeses

In a run, every Commander that escapes becomes a **Nemesis**: it gets a name,
rank 1 and a place on the map screen's Nemeses list. Later fights field
Nemeses still at large (one in a battle, up to two in an elite or the boss
fight), each commanding a chamber.

The game tallies the damage you deal with each weapon over the whole run. A
returning Nemesis is drilled against your favourite weapons at the moment you
storm its chamber: rank 1 counters your top weapon, rank 2 your top two, rank
3 your top three. Its title comes from its first trait (*Brask the Ironclad*
resists the Sword) and its Veterans share all its traits. It also has 30% more
HP per rank.

A Nemesis flees more readily (50%), and each escape ranks it up. At rank 3 it
fights to the death. Kill one to take it off the list and fill your Musou meter.

## Run

```
python3 -m musou
python3 -m musou --single --board 3x2 --garrison 15 --time 5
```

With no options it starts a run. `--single` plays one mission instead, set up
by the other options. In a run, `--board` and `--garrison` override every
fight, the boss included, which makes for quick runs to try the map and
progression: `python3 -m musou --board 2x1` gives every fight a single
chamber. The other mission options only apply with `--single`.

| Option | Default | Effect |
|---|---|---|
| `--single` | off | Play a single mission instead of a run. |
| `--board COLSxROWS` | `3x3` | Fortress size, from 1x2 up to 5x5. The Camp sits in the middle (rounded down and right). In a run, overrides every fight's board. |
| `--garrison N` | `30` | Soldiers plus Commander per chamber (at least 6). The reinforcement threshold, starting Veterans and counterattack size scale with it. In a run, overrides every fight's garrison. |
| `--time MINUTES` | none | Mission time limit. The HUD counts down (yellow under 1 minute, flashing red under 30s) and the mission fails at zero. Without a limit the HUD shows elapsed time. |
| `--allies N` | `24` | Allied soldiers for the whole mission. |
| `--captains N` | `4` | Allied captains for the whole mission. |
| `--no-boons` | off | Play without boon choices. |
| `--seed N` | random | Fixes the run's map, or the single mission's layout, and spawns; restarting replays them. |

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
| 1 - 6 | Switch weapon: Sword, Spear, Axe, Bow, Daggers, Magic |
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
| `e` red | Infantry (bold while it is coming for you) |
| `a` green | Ally (`A` while swinging) |
| `K` bold green | Allied captain (inverted while swinging) |
| `v` bold | Veteran |
| `{C}` magenta | Commander (inverted while winding up a slam) |
| red `.` ring | Commander slam danger zone |
| `E` / `V` yellow | Winding up an attack, so knock it away or step back |
| enemy flickering yellow | Burning |
| enemy cyan | Chilled (inverted cyan: frozen) |
| enemy flickering green | Poisoned |
| enemy underlined | Rooted |
| `~` yellow | Shock arc |
| `%` | Infantry tumbling from knockback |
| `e` magenta | Infantry recovering from stagger |
| `X` | Defeated |
| `!` blinking at the edge | Reinforcements about to arrive |
| `*` | Attack area (yellow = light, red = heavy, cyan = Musou) |
| `- \| / \` away from `@` | Spear thrust, or an arrow in flight |
| dim red `.` around `@` | Your heavy attack winding up |

## Layout

- `musou/game.py`: simulation (player, weapons, arrows, enemies, allies, chambers, counterattacks, combat log, stats). No curses here; all tuning constants are at the top.
- `musou/input.py`: key handling, held-key emulation and diagonal chords.
- `musou/run.py`: the run: map generation, node missions, rewards and what carries between missions. No curses.
- `musou/render.py`: curses battlefield, HUD, run map and end screens.
- `musou/__main__.py`: fixed 30 FPS loop.
- `tests/test_game.py`: headless tests covering the acceptance criteria.
