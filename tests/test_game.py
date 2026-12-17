import curses
import math
import time
import unittest

from musou import game as g
from musou.game import ASPECT, Game, Enemy
from musou.input import InputHandler

DT = 1.0 / g.FPS
# Random crits would make exact-damage checks depend on the seed; crit tests switch them back on.
g.CRIT_CHANCE = 0.0
# Likewise random flight and garrison traits; the Nemesis tests switch them back on.
g.FLEE_CHANCE = g.NEMESIS_FLEE_CHANCE = 0.0
g.TRAIT_CHANCE = 0.0


def run(game, seconds):
    for _ in range(int(seconds * g.FPS)):
        game.update(DT)


def battle(seed=1, room=(1, 0), allies=False):
    """A game where the player has just entered a hostile chamber, standing in its centre."""
    game = Game(60, 24, mission=g.CLASSIC, seed=seed)
    game.enter_room(room)
    if not allies:
        game.support_timer = math.inf
    return game


def arena(positions, seed=1):
    """A game with enemies only at the given offsets (visual units) from the player."""
    game = Game(60, 24, mission=g.CLASSIC, seed=seed)
    p = game.player
    game.enemies = [Enemy(p.x + dx, p.y + dy, game.rng) for dx, dy in positions]
    for e in game.enemies:
        e.cooldown = 99
    return game


def wait_until_ready(game):
    for _ in range(5 * g.FPS):
        if game.player.busy <= 0:
            return
        game.update(DT)
    raise AssertionError('player never became ready')


class SpawnAndPursuit(unittest.TestCase):
    def test_spawns_thirty_in_bounds(self):
        game = battle(seed=3)
        self.assertEqual(len(game.enemies), 30)
        for e in game.enemies:
            self.assertTrue(0 <= e.x <= game.max_x and 0 <= e.y <= game.max_y)

    def test_garrison_is_organised_into_squads(self):
        game = battle(seed=3)
        squads = {e.squad for e in game.enemies if e.kind is not g.COMMANDER}
        self.assertNotIn(None, squads)
        roles = sorted(sq.role for sq in squads)
        self.assertEqual(roles, ['flank', 'flank', 'guard', 'line', 'line'])
        self.assertEqual({sq.side for sq in squads if sq.role == 'flank'}, {-1, 1})

    def test_soldiers_form_up_instead_of_swarming(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=5)
        game.enter_room((1, 0), via='N')
        game.support_timer = math.inf
        game.player.invulnerable = 1e9
        run(game, 8)
        p = game.player
        alive = game.alive_enemies()
        cells = {(int(e.x), int(e.y / ASPECT)) for e in alive}
        self.assertGreaterEqual(len(cells), len(alive) - 2, 'enemies stacked into the same cells')
        close = sum(math.hypot(e.x - p.x, e.y - p.y) < 4 for e in alive)
        self.assertLessEqual(close, g.MAX_ENGAGED + 2, 'the whole crowd rushed the player')
        holding = [e for e in alive if e.slot and not e.engaged]
        self.assertGreater(len(holding), 15)
        near_slot = sum(math.hypot(e.x - e.slot[0], e.y - e.slot[1]) < 3 for e in holding)
        self.assertGreater(near_slot, len(holding) * 0.6, 'soldiers are not holding formation')

    def test_flanks_spread_around_the_player(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=5)
        game.enter_room((1, 0), via='N')
        game.support_timer = math.inf
        game.player.x = game.width / 2
        game.player.y = game.height * ASPECT / 2
        game.player.invulnerable = 1e9
        run(game, 8)
        p = game.player
        octants = {int((math.atan2(e.y - p.y, e.x - p.x) + math.pi) / (math.pi / 4)) % 8
                   for e in game.alive_enemies() if math.hypot(e.x - p.x, e.y - p.y) < 10}
        self.assertGreaterEqual(len(octants), 5, f'only attacked from one side, octants={octants}')

    def test_only_a_few_soldiers_engage_at_once(self):
        game = battle(seed=2)
        game.player.invulnerable = 1e9
        for _ in range(10 * g.FPS):
            game.update(DT)
            engaged = sum(e.engaged for e in game.alive_enemies() if e.squad)
            self.assertLessEqual(engaged, g.MAX_ENGAGED)

    def test_engaged_soldier_returns_to_formation_after_striking(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=5)
        game.enter_room((1, 0), via='N')
        game.support_timer = math.inf
        game.player.invulnerable = 1e9
        for _ in range(20 * g.FPS):
            game.update(DT)
            striker = next((e for e in game.alive_enemies()
                            if e.squad and e.engaged and e.state == 'windup' and e.windup <= DT), None)
            if striker:
                break
        self.assertIsNotNone(striker)
        game.update(DT)
        self.assertFalse(striker.engaged)

    def test_commander_holds_back_until_provoked(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.enter_room((1, 0), via='N')
        game.support_timer = math.inf
        game.player.invulnerable = 1e9
        boss = game.commander()
        start = (boss.x, boss.y)
        run(game, 5)
        self.assertFalse(boss.engaged)
        self.assertLess(math.hypot(boss.x - start[0], boss.y - start[1]), 3)
        boss.hp -= 1
        game.update(DT)
        self.assertTrue(boss.engaged)

    def test_broken_squad_falls_back_to_the_commander(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.enter_room((1, 0), via='N')
        game.support_timer = math.inf
        line = next(e.squad for e in game.enemies if e.squad and e.squad.role == 'line')
        members = [e for e in game.enemies if e.squad is line]
        for e in members[:-2]:
            e.alive = False
        game.update(DT)
        self.assertEqual(line.role, 'guard')
        boss = game.commander()
        for e in members[-2:]:
            self.assertAlmostEqual(math.hypot(e.slot[0] - boss.x, e.slot[1] - boss.y), g.GUARD_RANGE, delta=1.5)

    def test_guards_surround_the_player_once_the_commander_falls(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.enter_room((1, 0), via='N')
        game.support_timer = math.inf
        guards = next(e.squad for e in game.enemies if e.squad and e.squad.role == 'guard')
        game.commander().alive = False
        game.update(DT)
        self.assertEqual(guards.role, 'ring')

    def test_reinforcements_rebuild_the_line_first(self):
        game = battle(seed=4)
        game.player.invulnerable = 1e9
        for e in game.alive_enemies():
            if e.squad and e.squad.role in ('line', 'guard'):
                e.alive = False
        run(game, g.REINFORCE_WARNING + 0.2)
        self.assertTrue(any(e.squad.role == 'line' for e in game.alive_enemies() if e.squad))


class Attacks(unittest.TestCase):
    def test_light_hits_multiple_in_aim_direction_only(self):
        game = arena([(3, 0), (4, 2), (4, -2), (-4, 0), (0, 4)])
        game.request_attack('light')
        r = game.last_result
        self.assertEqual(r.hits, 3)
        self.assertEqual([e.hp < g.ENEMY_HP for e in game.enemies], [True, True, True, False, False])

    def test_aim_is_independent_of_movement(self):
        game = arena([(0, -4), (4, 0)])
        game.set_move((1, 0))
        game.set_aim((0, -1))
        game.request_attack('light')
        self.assertEqual(game.enemies[0].hp, g.ENEMY_HP - g.LIGHT_1.damage)
        self.assertEqual(game.enemies[1].hp, g.ENEMY_HP)

    def test_diagonal_aim(self):
        game = arena([(4, -4), (4, 0), (0, -4)])
        game.set_aim((1, -1))
        game.request_attack('light')
        self.assertLess(game.enemies[0].hp, g.ENEMY_HP)

    def test_three_stage_combo_and_reset(self):
        game = arena([(3, 0)])
        game.enemies[0].hp = 999
        game.request_attack('light')
        self.assertIs(game.player.current, g.LIGHT_1)
        self.assertEqual(game.player.combo_stage, 1)
        for stage, spec in ((2, g.LIGHT_2), (3, g.LIGHT_3)):
            run(game, game.player.busy - 0.1)
            game.request_attack('light')  # buffered during recovery
            for _ in range(15):
                game.update(DT)
                if game.player.current is spec:
                    break
            self.assertIs(game.player.current, spec)
            self.assertEqual(game.player.combo_stage, stage)
        wait_until_ready(game)
        run(game, g.COMBO_WINDOW + 0.1)
        self.assertEqual(game.player.combo_stage, 0)

        game.request_attack('light')
        run(game, 1.5)
        game.request_attack('light')
        self.assertIs(game.player.current, g.LIGHT_1, 'combo should reset after waiting')

    def test_combo_then_heavy_kills_fresh_enemy(self):
        game = arena([(3, 0)])
        game.request_attack('light')
        wait_until_ready(game)
        game.request_attack('light')
        self.assertTrue(game.enemies[0].alive)
        wait_until_ready(game)
        game.request_attack('heavy')
        run(game, 0.3)
        self.assertFalse(game.enemies[0].alive)

    def test_heavy_outclasses_light(self):
        self.assertGreater(g.HEAVY.reach, g.LIGHT_2.reach)
        self.assertGreater(g.HEAVY.damage, g.LIGHT_2.damage)
        self.assertGreater(g.HEAVY.startup + g.HEAVY.recovery, 2 * (g.LIGHT_2.startup + g.LIGHT_2.recovery))

        def pushed(kind):
            game = arena([(4, 0)])
            game.enemies[0].hp = 999
            x0 = game.enemies[0].x
            game.request_attack(kind)
            run(game, 1.0)
            return game.enemies[0].x - x0

        light, heavy = pushed('light'), pushed('heavy')
        self.assertGreater(heavy, light * 2.5)
        self.assertGreater(heavy, 7)

    def test_heavy_reaches_farther(self):
        game = arena([(10, 0), (9, 3)])
        game.request_attack('heavy')
        run(game, 0.3)
        self.assertEqual(game.last_result.hits, 2)

    def test_musou_needs_full_meter_and_consumes_it(self):
        game = arena([(5, 0), (12, 2), (19, -2), (26, 0), (-20, 0)])
        game.request_attack('musou')
        self.assertIsNone(game.player.current)
        game.player.meter = 100
        game.request_attack('musou')
        self.assertIs(game.player.current, g.THOUSAND_CUTS)
        self.assertEqual(game.player.meter, 0)
        run(game, g.duration(g.THOUSAND_CUTS))
        self.assertEqual(game.last_result.kills, 4)
        self.assertTrue(game.enemies[4].alive)
        self.assertEqual(game.stats.attacks, 1)

    def test_meter_builds_from_hits_and_kills(self):
        game = arena([(3, 0), (3, 2)])
        game.request_attack('light')
        self.assertAlmostEqual(game.player.meter, 2 * g.LIGHT_1.meter_per_hit)
        for e in game.enemies:
            e.hp = 1
        wait_until_ready(game)
        game.request_attack('light')
        self.assertAlmostEqual(game.player.meter,
                               2 * g.LIGHT_1.meter_per_hit + 2 * g.LIGHT_2.meter_per_hit + 2 * g.INFANTRY.meter_on_kill)

    def test_knocked_enemy_staggers_then_recovers(self):
        game = arena([(4, 0)])
        e = game.enemies[0]
        e.hp = 999
        game.request_attack('heavy')
        run(game, 0.25)
        self.assertEqual(e.state, 'stagger')
        self.assertTrue(e.tumbling)
        run(game, 2.0)
        self.assertEqual(e.state, 'chase')


class EnemyDamage(unittest.TestCase):
    def test_player_can_lose(self):
        game = battle(seed=2)
        run(game, 120)
        self.assertEqual(game.state, 'gameover')
        self.assertEqual(game.player.hp, 0)

    def test_survives_long_enough_to_experiment(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=2)
        game.enter_room((1, 0), via='N')
        run(game, 15)
        self.assertGreater(game.player.hp, 0)

    def test_attack_cap(self):
        game = battle(seed=2, allies=True)
        game.player.invulnerable = 1e9
        p = game.player
        for _ in range(300):
            game.update(DT)
            self.assertLessEqual(sum(e.state == 'windup' and e.target is p for e in game.enemies), g.MAX_ATTACKERS)


class Simulation(unittest.TestCase):
    def test_update_is_fast(self):
        game = battle(seed=1)
        game.player.invulnerable = 1e9
        start = time.perf_counter()
        run(game, 10)
        per_tick = (time.perf_counter() - start) / (10 * g.FPS)
        self.assertLess(per_tick, 0.005)

    def test_reinforcements_refill_the_field_while_boss_lives(self):
        game = battle(seed=4)
        game.player.invulnerable = 1e9
        for e in game.enemies[:20]:
            e.alive = False
        game.update(DT)
        self.assertEqual(game.room_wave, 0)
        self.assertTrue(game.reinforce_points)
        p = game.player
        for x, y in game.reinforce_points:
            self.assertGreaterEqual(math.hypot(x - p.x, y - p.y), 15)
        run(game, g.REINFORCE_WARNING + 0.1)
        self.assertEqual(game.room_wave, 1)
        self.assertEqual(len(game.alive_enemies()), g.ENEMY_COUNT)
        self.assertFalse(game.reinforce_points)
        self.assertGreater(max(e.hp for e in game.enemies), g.ENEMY_HP)
        self.assertEqual(game.state, 'playing')

    def test_waves_are_endless_while_boss_lives_and_corpses_are_pruned(self):
        game = battle(seed=4)
        game.player.invulnerable = 1e9
        boss = game.commander()
        boss.cooldown = 1e9
        for wave in range(1, 14):
            for e in game.alive_enemies():
                if e is not boss:
                    e.alive = False
            run(game, g.REINFORCE_WARNING + 0.2)
            self.assertEqual(game.room_wave, wave)
        run(game, g.CORPSE_TIME + 0.5)
        self.assertEqual(len(game.enemies), g.ENEMY_COUNT)
        self.assertFalse(game.room.claimed)
        capped = round(g.ENEMY_HP * (1 + g.WAVE_HP_GROWTH * (g.WAVE_SCALE_CAP - 1)))
        self.assertTrue(all(e.hp == capped for e in game.enemies if e.kind is g.INFANTRY))
        self.assertLess(capped, g.FINAL_CUT.damage)


def place(game, kind, dx, dy):
    p = game.player
    e = Enemy(p.x + dx, p.y + dy, game.rng, 1, kind)
    e.cooldown = 99
    game.enemies.append(e)
    return e


class EnemyTypes(unittest.TestCase):
    def test_garrison_has_veterans_and_one_boss(self):
        game = battle(seed=3)
        kinds = [e.kind for e in game.enemies]
        self.assertEqual(kinds.count(g.VETERAN), g.INITIAL_VETERANS)
        self.assertEqual(kinds.count(g.COMMANDER), 1)
        self.assertEqual(len(kinds), g.ENEMY_COUNT)

    def test_veteran_is_stronger(self):
        self.assertGreater(g.VETERAN.hp, g.INFANTRY.hp * 1.8)
        self.assertGreater(g.VETERAN.damage, g.INFANTRY.damage)
        self.assertGreater(g.VETERAN.windup, g.INFANTRY.windup)

    def test_light_attacks_cannot_interrupt_veteran(self):
        game = arena([])
        v = place(game, g.VETERAN, 3, 0)
        v.state, v.windup = 'windup', 0.5
        game.request_attack('light')
        self.assertEqual(v.state, 'windup')
        self.assertLess(v.hp, v.max_hp)
        wait_until_ready(game)
        game.request_attack('heavy')
        run(game, 0.25)
        self.assertEqual(v.state, 'stagger')

    def test_veteran_resists_knockback(self):
        def pushed(kind):
            game = arena([])
            e = place(game, kind, 4, 0)
            e.hp = 999
            x0 = e.x
            game.request_attack('heavy')
            run(game, 1.0)
            return e.x - x0
        self.assertLess(pushed(g.VETERAN), pushed(g.INFANTRY) * 0.6)
        self.assertLess(pushed(g.COMMANDER), 2.5)

    def test_commander_slam_is_telegraphed_and_dodgeable(self):
        for dodge in (False, True):
            game = arena([])
            boss = place(game, g.COMMANDER, 4, 0)
            boss.cooldown = 0
            game.update(DT)
            self.assertEqual(boss.state, 'windup')
            if dodge:
                game.set_move((-1, 0))
            run(game, g.COMMANDER.windup + 0.1)
            if dodge:
                self.assertEqual(game.player.hp, g.PLAYER_HP)
            else:
                self.assertEqual(game.player.hp, g.PLAYER_HP - g.COMMANDER_SLAM.damage)
            self.assertTrue(any(fx.spec is g.COMMANDER_SLAM for fx in game.effects))

    def test_only_musou_staggers_commander(self):
        game = arena([])
        boss = place(game, g.COMMANDER, 4, 0)
        game.request_attack('heavy')
        run(game, 0.25)
        self.assertNotEqual(boss.state, 'stagger')
        wait_until_ready(game)
        game.player.meter = 100
        game.request_attack('musou')
        self.assertEqual(boss.state, 'stagger')

    def test_big_body_is_easier_to_hit(self):
        game = arena([])
        boss = place(game, g.COMMANDER, g.LIGHT_1.reach + 1.0, 0)
        game.request_attack('light')
        self.assertLess(boss.hp, boss.max_hp)

    def test_commander_kill_rewards(self):
        game = arena([])
        boss = place(game, g.COMMANDER, 3, 0)
        boss.hp = 1
        game.player.hp = 50
        game.request_attack('light')
        self.assertFalse(boss.alive)
        self.assertEqual(game.stats.commanders, 1)
        self.assertGreaterEqual(game.player.meter, g.COMMANDER.meter_on_kill)
        self.assertEqual(game.player.hp, 50)

    def test_reinforcements_never_bring_another_boss(self):
        game = battle(seed=4)
        game.player.invulnerable = 1e9
        for _ in range(5):
            for e in game.alive_enemies():
                if e.kind is not g.COMMANDER:
                    e.alive = False
            run(game, g.REINFORCE_WARNING + 0.2)
            self.assertEqual(sum(e.kind is g.COMMANDER for e in game.alive_enemies()), 1)

    def test_bodies_do_not_overlap(self):
        game = battle(seed=6)
        game.player.invulnerable = 1e9
        boss = game.commander()
        boss.cooldown = 0
        run(game, 6)
        for e in game.alive_enemies():
            if e is not boss:
                self.assertGreater(math.hypot(e.x - boss.x, e.y - boss.y),
                                   (g.COMMANDER.radius + e.kind.radius) * 0.8)


def walk(game, direction, seconds=3.0):
    game.set_move(direction)
    start = game.room
    for _ in range(int(seconds * g.FPS)):
        game.update(DT)
        if game.room is not start:
            break
    game.set_move((0, 0))


def kill_all(game):
    for e in game.alive_enemies():
        e.alive = False
    game.update(DT)


class Rooms(unittest.TestCase):
    def test_starts_in_empty_claimed_camp(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        self.assertEqual(game.room.name, 'Camp')
        self.assertTrue(game.room.claimed)
        self.assertEqual(game.enemies, [])
        self.assertEqual(sorted(game.doors()), ['E', 'N', 'S', 'W'])
        self.assertEqual(game.chambers_total, 8)
        run(game, 5)
        self.assertEqual(game.enemies, [])

    def test_walking_through_a_doorway_enters_the_next_room(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        walk(game, (1, 0))
        self.assertEqual(game.room.name, 'East Barracks')
        self.assertLess(game.player.x, 3)
        lo, hi = game.door_cells('W')
        self.assertTrue(lo <= int(game.player.y / ASPECT) <= hi)

    def test_garrison_spawns_away_from_the_entrance(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        walk(game, (0, -1))
        self.assertEqual(game.room.name, 'North Gate')
        p = game.player
        self.assertEqual(len(game.alive_enemies()), g.ENEMY_COUNT)
        self.assertGreater(min(math.hypot(e.x - p.x, e.y - p.y) for e in game.enemies), 8)
        self.assertLess(game.commander().y, p.y - 10)

    def test_walls_outside_doorways_block(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.y = 2.0
        walk(game, (1, 0))
        self.assertEqual(game.room.name, 'Camp')
        self.assertAlmostEqual(game.player.x, game.max_x)

    def test_can_retreat_from_a_hostile_room(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.invulnerable = 1e9
        walk(game, (1, 0))
        walk(game, (-1, 0), seconds=1.0)
        self.assertEqual(game.room.name, 'Camp')
        self.assertEqual(game.enemies, [])

    def test_killing_boss_stops_reinforcements_then_clearing_claims(self):
        game = battle(seed=2)
        game.player.invulnerable = 1e9
        for e in game.alive_enemies()[:20]:
            if e.kind is not g.COMMANDER:
                e.alive = False
        game.update(DT)
        self.assertTrue(game.reinforce_points)
        game.commander().alive = False
        game.update(DT)
        self.assertFalse(game.reinforce_points)
        run(game, g.REINFORCE_WARNING + 0.5)
        self.assertEqual(game.room_wave, 0)
        self.assertFalse(game.room.claimed)
        game.player.hp = 40
        kill_all(game)
        self.assertTrue(game.room.claimed)
        self.assertEqual(game.stats.rooms_claimed, 1)
        self.assertEqual(game.player.hp, 40)

    def test_claimed_room_stays_empty_and_can_be_left(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.invulnerable = 1e9
        walk(game, (1, 0))
        kill_all(game)
        walk(game, (-1, 0))
        self.assertEqual(game.room.name, 'Camp')
        walk(game, (1, 0))
        self.assertEqual(game.room.name, 'East Barracks')
        self.assertEqual(game.enemies, [])

    def test_later_chambers_are_tougher(self):
        game = battle(seed=1, room=(1, 0))
        first = game.commander().max_hp
        kill_all(game)
        game.enter_room((1, 2))
        self.assertGreater(game.commander().max_hp, first)
        self.assertEqual(sum(e.kind is g.VETERAN for e in game.enemies), g.INITIAL_VETERANS + 1)

    def test_claiming_every_chamber_wins(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        for pos, room in game.rooms.items():
            if not room.claimed:
                game.enter_room(pos)
                kill_all(game)
        self.assertEqual(game.state, 'victory')
        self.assertEqual(game.stats.rooms_claimed, 8)



def claim(game, *positions):
    for pos in positions:
        game.rooms[pos].claimed = True


def declare_assault(game):
    game.assault_timer = 0
    game.update(DT)
    return game.assault


class Territory(unittest.TestCase):
    def test_garrison_persists_recovers_and_refills_while_you_are_away(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.invulnerable = 1e9
        walk(game, (1, 0))
        boss = game.commander()
        boss.hp = 100
        for e in game.alive_enemies()[:5]:
            if e is not boss:
                e.alive = False
        survivors = len(game.alive_enemies())
        walk(game, (-1, 0))
        self.assertEqual(game.room.name, 'Camp')
        run(game, 20)
        walk(game, (1, 0))
        self.assertEqual(game.room.name, 'East Barracks')
        self.assertEqual(survivors, g.ENEMY_COUNT - 5)
        self.assertEqual(len(game.alive_enemies()), g.ENEMY_COUNT)
        self.assertIs(game.commander(), boss)
        self.assertAlmostEqual(boss.hp, 100 + boss.max_hp * g.GARRISON_REGEN * 20, delta=boss.max_hp * g.GARRISON_REGEN)
        p = game.player
        self.assertGreater(min(math.hypot(e.x - p.x, e.y - p.y) for e in game.alive_enemies()), 5)

    def test_claimed_neighbours_send_allies_who_fight_soldiers_only(self):
        game = battle(seed=1, room=(1, 0), allies=True)
        game.player.invulnerable = 1e9
        run(game, g.ALLY_FIRST + 0.1)
        self.assertEqual(len(game.allies), g.ALLY_SQUAD)
        door = game.door_point('S')
        for a in game.allies:
            self.assertLess(math.hypot(a.x - door[0], a.y - door[1]), 5)
        boss = game.commander()
        boss.cooldown = 1e9
        run(game, 20)
        self.assertGreater(game.stats.ally_kills, 0)
        self.assertEqual(boss.hp, boss.max_hp)

    def test_no_allies_without_a_claimed_neighbour(self):
        game = battle(seed=1, room=(0, 0), allies=True)
        game.player.invulnerable = 1e9
        run(game, 5)
        self.assertEqual(game.allies, [])

    def test_barracks_enlarge_squads(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 1))
        game.enter_room((2, 0))
        game.player.invulnerable = 1e9
        run(game, g.ALLY_FIRST + 0.1)
        self.assertEqual(len(game.allies), g.ALLY_SQUAD + g.BARRACKS_SQUAD_BONUS)

    def test_enemies_attack_allies(self):
        game = battle(seed=1, room=(1, 0), allies=True)
        game.player.invulnerable = 1e9
        run(game, 30)
        self.assertGreater(game.stats.allies_lost, 0)

    def test_no_assaults_until_a_chamber_is_held(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        run(game, g.ASSAULT_FIRST + 5)
        self.assertIsNone(game.assault)

    def test_chamber_without_a_captain_falls_on_arrival(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 1))
        assault = declare_assault(game)
        self.assertIs(assault.target, game.rooms[(2, 1)])
        self.assertIn((assault.source.gx, assault.source.gy), [(2, 0), (2, 2)])
        self.assertEqual(assault.timer, g.ASSAULT_WARNING)
        run(game, g.ASSAULT_WARNING - 0.1)
        target = game.rooms[(2, 1)]
        self.assertTrue(target.claimed)
        run(game, 0.2)
        self.assertFalse(target.claimed)
        self.assertEqual(len(target.garrison), g.ASSAULT_SIZE)
        self.assertEqual(game.stats.rooms_lost, 1)
        self.assertEqual(game.held, 0)
        self.assertIsNone(game.assault)
        game.enter_room((2, 1))
        self.assertEqual(len(game.alive_enemies()), g.ASSAULT_SIZE)
        self.assertIsNone(game.commander())

    def test_defending_in_person_holds_the_chamber(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.invulnerable = 1e9
        claim(game, (2, 1))
        game.enter_room((2, 1))
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        self.assertTrue(game.room.defending)
        self.assertFalse(game.room.claimed)
        self.assertEqual(len(game.alive_enemies()), g.ASSAULT_SIZE)
        p = game.player
        self.assertGreater(min(math.hypot(e.x - p.x, e.y - p.y) for e in game.alive_enemies()), 8)
        kill_all(game)
        self.assertTrue(game.room.claimed)
        self.assertEqual(game.stats.assaults_repelled, 1)
        self.assertEqual(game.stats.rooms_lost, 0)

    def test_walking_out_of_a_defence_loses_the_chamber(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.invulnerable = 1e9
        claim(game, (2, 1))
        game.enter_room((2, 1))
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        game.enter_room((1, 1))
        self.assertEqual(game.stats.rooms_lost, 1)
        self.assertFalse(game.rooms[(2, 1)].claimed)
        self.assertTrue(game.rooms[(2, 1)].garrison)

    def test_killing_the_marching_commander_calls_off_the_assault(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 1))
        assault = declare_assault(game)
        game.enter_room((assault.source.gx, assault.source.gy))
        game.commander().alive = False
        game.update(DT)
        self.assertIsNone(game.assault)
        run(game, g.ASSAULT_WARNING)
        self.assertTrue(game.rooms[(2, 1)].claimed)

    def test_camp_is_never_attacked(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 1))
        for _ in range(20):
            game.assaults.clear()
            self.assertIsNot(declare_assault(game).target, game.room)

    def test_fort_shields_its_neighbours(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 1), (2, 2))
        for _ in range(20):
            game.assaults.clear()
            assault = declare_assault(game)
            self.assertIs(assault.target, game.rooms[(2, 2)])

    def test_tower_gives_earlier_warning(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 0), (2, 1))
        self.assertEqual(declare_assault(game).timer, g.ASSAULT_WARNING + g.TOWER_WARNING_BONUS)

    def test_gate_halves_reinforcement_waves(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (1, 0))
        game.enter_room((0, 0))
        game.support_timer = math.inf
        game.player.invulnerable = 1e9
        for e in game.enemies[:20]:
            e.alive = False
        run(game, g.REINFORCE_WARNING + 0.2)
        self.assertEqual(game.room_wave, 1)
        self.assertEqual(len(game.alive_enemies()), 20)

    def test_armory_strips_veteran_armour_next_door(self):
        for armory in (False, True):
            game = Game(60, 24, mission=g.CLASSIC, seed=1)
            if armory:
                claim(game, (0, 2))
            game.enter_room((0, 1))
            game.enemies = []
            v = place(game, g.VETERAN, 3, 0)
            v.state, v.windup = 'windup', 0.5
            game.request_attack('light')
            self.assertEqual(v.state, 'stagger' if armory else 'windup')

    def test_keep_weakens_commanders_next_door(self):
        def damage(keep):
            game = Game(60, 24, mission=g.CLASSIC, seed=1)
            if keep:
                claim(game, (0, 0))
            game.enter_room((1, 0))
            game.enemies = []
            boss = place(game, g.COMMANDER, 3, 0)
            game.request_attack('light')
            return boss.max_hp - boss.hp
        self.assertEqual(damage(True), round(damage(False) * g.KEEP_COMMANDER_DAMAGE))

    def test_update_is_fast_with_allies(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (0, 0), (2, 0), (0, 1), (2, 1))
        game.enter_room((1, 0))
        game.player.invulnerable = 1e9
        run(game, 3)
        self.assertEqual(len(game.allies), 3 * (g.ALLY_SQUAD + 2 * g.BARRACKS_SQUAD_BONUS))
        start = time.perf_counter()
        run(game, 10)
        self.assertLess((time.perf_counter() - start) / (10 * g.FPS), 0.005)


def armed(weapon, positions):
    game = arena(positions)
    game.select_weapon(g.WEAPONS.index(weapon))
    for e in game.enemies:
        e.hp = e.max_hp = 1000
    return game


def perk_map(game):
    return {pos: r.perk for pos, r in game.rooms.items()}


class Missions(unittest.TestCase):
    def test_classic_layout_keeps_the_original_board(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        self.assertEqual(game.rooms[(0, 0)].name, 'North-West Keep')
        self.assertEqual(game.rooms[(2, 2)].name, 'South-East Fort')
        self.assertEqual(game.rooms[(1, 1)].perk, 'camp')

    def test_layout_is_redrawn_each_run(self):
        layouts = {tuple(sorted(perk_map(Game(60, 24, seed=s)).items())) for s in range(10)}
        self.assertGreater(len(layouts), 5)

    def test_same_seed_gives_same_layout(self):
        self.assertEqual(perk_map(Game(60, 24, seed=7)), perk_map(Game(60, 24, seed=7)))

    def test_small_board_draws_a_varying_set_of_distinct_perks(self):
        sets = set()
        for s in range(20):
            game = Game(60, 24, seed=s, mission=g.Mission(2, 2))
            perks = [r.perk for r in game.rooms.values() if r.perk != 'camp']
            self.assertEqual(len(perks), 3)
            self.assertEqual(len(set(perks)), 3)
            sets.add(frozenset(perks))
        self.assertGreater(len(sets), 3)

    def test_big_board_uses_every_perk_before_repeating(self):
        game = Game(60, 24, seed=3, mission=g.Mission(3, 3))
        perks = [r.perk for r in game.rooms.values() if r.perk != 'camp']
        self.assertEqual(set(perks), set(g.PERK_POOL))

    def test_board_size_sets_rooms_and_doors(self):
        game = Game(60, 24, seed=1, mission=g.Mission(5, 1))
        self.assertEqual(game.chambers_total, 4)
        self.assertEqual(game.home, (2, 0))
        self.assertEqual(sorted(game.doors()), ['E', 'W'])
        names = [r.name for r in game.rooms.values()]
        self.assertEqual(len(names), len(set(names)))

    def test_room_names_are_unique_on_the_largest_board(self):
        game = Game(60, 24, seed=1, mission=g.Mission(5, 5))
        names = [r.name for r in game.rooms.values()]
        self.assertEqual(len(names), len(set(names)))

    def test_invalid_missions_are_rejected(self):
        for kwargs in ({'cols': 1, 'rows': 1}, {'cols': 6, 'rows': 1}, {'garrison': 5}):
            with self.assertRaises(ValueError):
                g.Mission(**kwargs)

    def test_garrison_size_sets_chamber_strength(self):
        game = Game(60, 24, seed=1, mission=g.Mission(3, 3, garrison=15, layout=g.CLASSIC_LAYOUT))
        game.enter_room((1, 0))
        alive = game.alive_enemies()
        self.assertEqual(len(alive), 15)
        self.assertEqual(sum(e.kind is g.COMMANDER for e in alive), 1)
        self.assertEqual(sum(e.kind is g.VETERAN for e in alive), 3)

    def test_small_garrison_refills_to_its_own_size(self):
        game = Game(60, 24, seed=1, mission=g.Mission(3, 3, garrison=15, layout=g.CLASSIC_LAYOUT))
        game.enter_room((1, 0))
        game.support_timer = math.inf
        game.player.invulnerable = 1e9
        soldiers = [e for e in game.alive_enemies() if e.kind is not g.COMMANDER]
        for e in soldiers[:8]:
            e.alive = False
        run(game, g.REINFORCE_WARNING + 0.5)
        self.assertEqual(len(game.alive_enemies()), 15)

    def test_assaults_scale_with_garrison(self):
        game = Game(60, 24, seed=1, mission=g.Mission(3, 3, garrison=15, layout=g.CLASSIC_LAYOUT))
        claim(game, (2, 1))
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        self.assertEqual(len(game.rooms[(2, 1)].garrison), 9)

    def test_untimed_mission_has_no_deadline(self):
        game = Game(60, 24, seed=1, mission=g.CLASSIC)
        self.assertIsNone(game.time_left)
        run(game, 5)
        self.assertEqual(game.state, 'playing')

    def test_mission_fails_when_time_runs_out(self):
        game = Game(60, 24, seed=1, mission=g.Mission(time_limit=3.0))
        run(game, 2)
        self.assertEqual(game.state, 'playing')
        self.assertAlmostEqual(game.time_left, 1.0, delta=DT * 2)
        run(game, 1.5)
        self.assertEqual(game.state, 'timeout')
        self.assertEqual(game.time_left, 0.0)
        frozen = game.time
        run(game, 1)
        self.assertEqual(game.time, frozen)


class Pressure(unittest.TestCase):
    def leave_for(self, game, room, seconds):
        game.enter_room((1, 1))
        run(game, seconds)
        game.enter_room(room)

    def test_refill_is_limited_by_time_away(self):
        game = battle(room=(1, 0))
        for e in [e for e in game.alive_enemies() if e.kind is not g.COMMANDER][:10]:
            e.alive = False
        game.update(DT)
        self.leave_for(game, (1, 0), g.GARRISON_REFILL * 2 + 0.1)
        self.assertEqual(len(game.alive_enemies()), g.ENEMY_COUNT - 8)

    def test_no_refill_once_the_commander_is_dead(self):
        game = battle(room=(1, 0))
        game.commander().alive = False
        for e in game.alive_enemies()[:10]:
            e.alive = False
        game.update(DT)
        before = len(game.alive_enemies())
        self.leave_for(game, (1, 0), 30)
        self.assertEqual(len(game.alive_enemies()), before)

    def test_reinforcement_waves_do_not_heal(self):
        game = battle(room=(1, 0))
        game.player.hp = 50
        for e in [e for e in game.alive_enemies() if e.kind is not g.COMMANDER][:20]:
            e.alive = False
        for e in game.alive_enemies():
            e.cooldown = 99
        run(game, g.REINFORCE_WARNING + 0.5)
        self.assertGreater(game.room_wave, 0)
        self.assertEqual(game.player.hp, 50)

    def test_two_assaults_can_march_at_once(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 1), (0, 1))
        first = declare_assault(game)
        second = declare_assault(game)
        self.assertEqual(len(game.assaults), 2)
        self.assertIsNot(first.target, second.target)
        self.assertIsNot(first.source, second.source)
        game.assault_timer = 0
        game.update(DT)
        self.assertEqual(len(game.assaults), g.MAX_ASSAULTS)

    def test_arriving_during_a_siege_saves_the_chamber(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.invulnerable = 1e9
        game.enter_room((2, 1))
        game.support_timer = math.inf
        kill_all(game)
        game.enter_room((1, 1))
        assault = declare_assault(game)
        run(game, g.ASSAULT_WARNING + 2)
        self.assertTrue(assault.besieging)
        game.enter_room((2, 1))
        self.assertEqual(game.assaults, [])
        self.assertTrue(game.room.defending)
        self.assertIn(game.room.captain, game.allies)
        self.assertEqual(len(game.alive_enemies()), g.ASSAULT_SIZE)
        kill_all(game)
        self.assertTrue(game.room.claimed)
        self.assertEqual(game.stats.rooms_lost, 0)
        self.assertEqual(game.stats.assaults_repelled, 1)

    def test_short_missions_bring_assaults_sooner(self):
        game = Game(60, 24, seed=1, mission=g.Mission(time_limit=300, layout=g.CLASSIC_LAYOUT))
        self.assertEqual(game.assault_tempo, 0.5)
        self.assertEqual(game.assault_timer, g.ASSAULT_FIRST * 0.5)
        claim(game, (2, 1))
        self.assertEqual(declare_assault(game).timer, g.ASSAULT_WARNING_MIN)
        self.assertLessEqual(game.assault_timer, g.ASSAULT_INTERVAL[1] * 0.5)


class Reserves(unittest.TestCase):
    def test_ally_squads_draw_on_a_limited_reserve(self):
        game = Game(60, 24, seed=1, mission=g.Mission(allies=2, layout=g.CLASSIC_LAYOUT))
        game.enter_room((1, 0))
        run(game, g.ALLY_FIRST + 0.1)
        self.assertEqual(sum(a.kind is g.ALLY for a in game.allies), 2)
        self.assertEqual(game.reserve, 0)
        for a in game.allies:
            a.alive = False
        game.support_timer = 0
        game.update(DT)
        self.assertEqual(sum(a.alive for a in game.allies), 0)

    def test_survivors_return_to_the_reserve_and_the_dead_do_not(self):
        game = battle(room=(1, 0), allies=True)
        run(game, g.ALLY_FIRST + 0.1)
        sent = [a for a in game.allies if a.kind is g.ALLY]
        self.assertEqual(game.reserve, g.ALLY_RESERVE - len(sent))
        sent[0].alive = False
        game.enter_room((1, 1))
        self.assertEqual(game.reserve, g.ALLY_RESERVE - 1)


class Captains(unittest.TestCase):
    def claimed_with_captain(self, pos=(2, 1)):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        game.player.invulnerable = 1e9
        game.enter_room(pos)
        game.support_timer = math.inf
        kill_all(game)
        self.assertTrue(game.rooms[pos].claimed)
        return game

    def test_captain_sits_between_veteran_and_commander(self):
        for stat in ('hp', 'damage'):
            self.assertGreater(getattr(g.CAPTAIN, stat), getattr(g.VETERAN, stat))
            self.assertLess(getattr(g.CAPTAIN, stat), getattr(g.COMMANDER, stat) * 0.8)

    def test_claiming_posts_a_captain(self):
        game = self.claimed_with_captain()
        captain = game.rooms[(2, 1)].captain
        self.assertIs(captain.kind, g.CAPTAIN)
        self.assertIn(captain, game.allies)
        self.assertIsNone(game.rooms[game.home].captain)

    def test_captain_keeps_its_wounds_between_visits(self):
        game = self.claimed_with_captain()
        captain = game.rooms[(2, 1)].captain
        captain.hp = 50
        game.enter_room((1, 1))
        self.assertNotIn(captain, game.allies)
        game.enter_room((2, 1))
        self.assertIn(captain, game.allies)
        self.assertEqual(captain.hp, 50)

    def test_captain_fights_beside_you_in_a_defence(self):
        game = self.claimed_with_captain()
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        self.assertTrue(game.room.defending)
        captain = game.rooms[(2, 1)].captain
        run(game, 3)
        self.assertIsNotNone(captain.target)
        self.assertIn(captain.target, game.enemies)

    def test_captain_holds_a_besieged_chamber_until_it_falls(self):
        game = self.claimed_with_captain()
        captain = game.rooms[(2, 1)].captain
        game.enter_room((1, 1))
        assault = declare_assault(game)
        run(game, assault.timer + 0.1)
        self.assertTrue(assault.besieging)
        run(game, 5)
        self.assertTrue(game.rooms[(2, 1)].claimed)
        self.assertAlmostEqual(captain.hp, g.CAPTAIN.hp - 5 * g.ASSAULT_SIZE * g.CAPTAIN_SIEGE_DAMAGE, delta=2)
        run(game, captain.hp / (g.ASSAULT_SIZE * g.CAPTAIN_SIEGE_DAMAGE) + 0.1)
        self.assertIsNone(game.rooms[(2, 1)].captain)
        self.assertEqual(game.stats.captains_lost, 1)
        self.assertFalse(game.rooms[(2, 1)].claimed)
        self.assertEqual(game.assaults, [])

    def test_walking_out_of_a_defence_sends_the_captain_back_to_reserve(self):
        game = self.claimed_with_captain()
        self.assertEqual(game.captains_spare, g.CAPTAIN_RESERVE - 1)
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        game.enter_room((1, 1))
        self.assertIsNone(game.rooms[(2, 1)].captain)
        self.assertEqual(game.stats.captains_lost, 0)
        self.assertEqual(game.captains_spare, g.CAPTAIN_RESERVE)

    def test_chamber_holds_while_you_defend_it_after_its_captain_falls(self):
        game = self.claimed_with_captain((1, 0))
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        game.support_timer = 0
        game.update(DT)
        sent = sum(a.kind is g.ALLY for a in game.allies)
        self.assertGreater(sent, 0)
        captain = game.room.captain
        game._hurt_ally(captain, captain.hp)
        self.assertIsNone(game.room.captain)
        self.assertEqual(game.stats.captains_lost, 1)
        self.assertTrue(game.room.defending)
        self.assertEqual(game.stats.rooms_lost, 0)
        kill_all(game)
        self.assertTrue(game.room.claimed)
        self.assertEqual(game.stats.assaults_repelled, 1)

    def test_leaving_a_captainless_defence_loses_the_chamber_and_allies_fall_back(self):
        game = self.claimed_with_captain((1, 0))
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        game.support_timer = 0
        game.update(DT)
        captain = game.room.captain
        game._hurt_ally(captain, captain.hp)
        sent = sum(a.alive and a.kind is g.ALLY for a in game.allies)
        reserve = game.reserve
        game.enter_room((1, 1))
        self.assertFalse(game.rooms[(1, 0)].claimed)
        self.assertEqual(game.stats.rooms_lost, 1)
        self.assertEqual(game.reserve, reserve + sent)

    def test_captains_are_limited(self):
        game = Game(60, 24, seed=1, mission=g.Mission(captains=1, layout=g.CLASSIC_LAYOUT))
        game.player.invulnerable = 1e9
        for pos in ((2, 1), (0, 1)):
            game.enter_room(pos)
            game.support_timer = math.inf
            kill_all(game)
        self.assertIsNotNone(game.rooms[(2, 1)].captain)
        self.assertIsNone(game.rooms[(0, 1)].captain)
        self.assertEqual(game.captains_spare, 0)

    def test_spare_captain_takes_an_empty_chamber_on_your_next_visit(self):
        game = Game(60, 24, seed=1, mission=g.Mission(captains=0, layout=g.CLASSIC_LAYOUT))
        claim(game, (2, 1))
        game.captains_spare = 1
        game.enter_room((2, 1))
        self.assertIsNotNone(game.rooms[(2, 1)].captain)
        self.assertEqual(game.captains_spare, 0)

    def test_captains_do_not_count_against_ally_squads(self):
        game = self.claimed_with_captain((1, 0))
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        self.assertTrue(game.room.defending)
        self.assertIn(game.rooms[(1, 0)].captain, game.allies)
        game.support_timer = 0
        game.update(DT)
        self.assertEqual(sum(a.kind is g.ALLY for a in game.allies), g.ALLY_SQUAD)


def with_boons(game, *keys):
    for key in keys:
        boon = g.BOONS_BY_KEY[key]
        if boon.slot:
            game.boons[boon.slot] = boon
        else:
            game.upgrades.add(key)
    return game


class Boons(unittest.TestCase):
    def boon_game(self, seed=1):
        return Game(60, 24, seed=seed, mission=g.Mission(boons=True, layout=g.CLASSIC_LAYOUT))

    def test_mission_opens_with_a_choice_of_three_status_boons(self):
        game = self.boon_game()
        self.assertEqual(game.state, 'boon')
        self.assertEqual(len(game.offer), 3)
        self.assertTrue(all(b.slot and b.status for b in game.offer))

    def test_time_stands_still_while_choosing(self):
        game = self.boon_game()
        run(game, 2)
        self.assertEqual(game.time, 0)

    def test_choosing_fills_the_slot_and_resumes(self):
        game = self.boon_game()
        boon = game.offer[1]
        game.choose_boon(1)
        self.assertEqual(game.state, 'playing')
        self.assertIs(game.boons[boon.slot], boon)

    def test_claiming_a_chamber_offers_another_choice(self):
        game = self.boon_game()
        game.choose_boon(0)
        game.player.invulnerable = 1e9
        game.enter_room((1, 0))
        game.support_timer = math.inf
        kill_all(game)
        self.assertEqual(game.state, 'boon')

    def test_no_offer_after_repelling_an_assault(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        claim(game, (2, 1))
        game.enter_room((2, 1))
        game.mission = g.Mission(boons=True, layout=g.CLASSIC_LAYOUT)
        declare_assault(game)
        run(game, g.ASSAULT_WARNING + 0.1)
        kill_all(game)
        self.assertEqual(game.stats.assaults_repelled, 1)
        self.assertEqual(game.state, 'playing')

    def test_upgrades_need_their_status_and_duos_lead_the_offer(self):
        game = self.boon_game()
        offered = {b.key for _ in range(30) for b in (game._offer_boons() or game.offer)}
        self.assertFalse(offered & {'wildfire', 'deep-freeze', 'conductor', 'thunderfrost', 'overload'})
        with_boons(game, 'chill-light', 'shock-finisher')
        game._offer_boons()
        self.assertEqual(game.offer[0].key, 'thunderfrost')

    def test_a_new_status_for_a_filled_slot_replaces_it(self):
        game = with_boons(self.boon_game(), 'burn-light')
        game.offer = [g.BOONS_BY_KEY['shock-light']]
        self.assertIs(game.replaces(game.offer[0]), g.BOONS_BY_KEY['burn-light'])
        game.choose_boon(0)
        self.assertEqual(game.statuses(), {'shock'})


class Statuses(unittest.TestCase):
    def test_burn_ticks_and_spreads_when_its_victim_dies(self):
        game = with_boons(armed(g.SWORD, [(3, 0), (12, 0)]), 'burn-light')
        target, bystander = game.enemies
        game.request_attack('light')
        self.assertGreater(target.burn, 0)
        hp = target.hp
        run(game, 1.0 + DT)
        self.assertEqual(hp - target.hp, 2 * g.BURN_TICK_DAMAGE)
        bystander.x = target.x + g.BURN_SPREAD - 1
        target.hp = 1
        run(game, g.BURN_TICK)
        self.assertFalse(target.alive)
        self.assertGreater(bystander.burn, 0)
        self.assertEqual(game.stats.status_kills, 1)

    def test_chill_stacks_freeze_and_shatter(self):
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'chill-light')
        e = game.enemies[0]
        p = game.player
        for stacks in range(1, 4):
            wait_until_ready(game)
            e.x, e.y, e.kbx, e.kby = p.x + 3, p.y, 0.0, 0.0
            game.request_attack('light')
            self.assertEqual(e.chill, stacks)
        self.assertGreater(e.frozen, 0)
        self.assertEqual(e.state, 'stagger')
        wait_until_ready(game)
        e.x, e.y, e.kbx, e.kby = p.x + 3, p.y, 0.0, 0.0
        hp = e.hp
        game.request_attack('heavy')
        run(game, g.WHIRLWIND.startup + DT)
        self.assertEqual(e.chill, 0)
        self.assertEqual(hp - e.hp, round(g.WHIRLWIND.damage * (1 + g.SHATTER_BONUS * 3)))
        self.assertEqual(game.stats.shatters, 1)

    def test_deep_freeze_freezes_at_two_and_commanders_never_freeze(self):
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'chill-light', 'deep-freeze')
        e = game.enemies[0]
        boss = place(game, g.COMMANDER, 4, 2)
        for _ in range(2):
            game._apply_chill(e)
            game._apply_chill(boss)
            game._apply_chill(boss)
        self.assertGreater(e.frozen, 0)
        self.assertEqual(boss.frozen, 0)
        self.assertEqual(boss.chill, g.DEEP_FREEZE_MAX - 1)

    def test_chill_slows_movement(self):
        game = arena([(20, 0), (20, 10)])
        cold, warm = game.enemies
        cold.chill, cold.chill_time = 2, 99
        cold.squad = warm.squad = None
        cold.speed = warm.speed = 5.0
        start = [(e.x, e.y) for e in game.enemies]
        run(game, 0.5)
        moved = [math.hypot(e.x - x, e.y - y) for e, (x, y) in zip(game.enemies, start)]
        self.assertLess(moved[0], moved[1] * 0.75)

    def test_shock_arcs_to_the_two_nearest_in_range_once_per_attack(self):
        game = with_boons(armed(g.SWORD, [(3, 0), (5, 3), (6, -3), (7, 0), (3 + g.SHOCK_RANGE + 3, 0)]), 'shock-light')
        game.request_attack('light')
        self.assertEqual(len(game.arcs), g.SHOCK_JUMPS * 2)
        far = game.enemies[4]
        self.assertEqual(far.hp, 1000)

    def test_conductor_reaches_more_foes(self):
        game = with_boons(armed(g.SPEAR, [(3, 0)] + [(3 + i, 4) for i in range(5)]), 'shock-light', 'conductor')
        source = game.enemies[0]
        game._shock_from(source, g.Strike(g.THRUST))
        self.assertEqual(len(game.arcs), g.CONDUCTOR_JUMPS)

    def test_overload_explodes_burning_foes_hit_by_an_arc(self):
        game = with_boons(armed(g.SWORD, [(3, 0), (6, 0), (8, 2)]), 'shock-light', 'overload')
        source, burning, bystander = game.enemies
        burning.burn = 3.0
        game._shock_from(source, g.Strike(g.LIGHT_1))
        self.assertEqual(burning.burn, 0)
        self.assertEqual(bystander.hp, 1000 - g.SHOCK_DAMAGE - g.OVERLOAD_DAMAGE)

    def test_thunderfrost_shatters_send_out_an_arc(self):
        game = with_boons(armed(g.SWORD, [(3, 0), (6, 0)]), 'chill-light', 'thunderfrost')
        game.enemies[0].chill, game.enemies[0].chill_time = 1, 99
        game.request_attack('heavy')
        run(game, g.HEAVY.startup + DT)
        self.assertTrue(game.arcs)


def finisher(game, stage):
    """Starts the heavy that follows `stage` lights (C1 is stage 0)."""
    game.player.combo_stage, game.player.combo_timer = stage, 1.0
    game.request_attack('heavy')
    spec = game.player.current
    run(game, spec.startup + DT)
    return spec


class FinisherBoons(unittest.TestCase):
    def test_finisher_boons_skip_c1_and_c2(self):
        for stage in (0, 1):
            game = with_boons(armed(g.SWORD, [(3, 0)]), 'burn-finisher')
            finisher(game, stage)
            self.assertLess(game.enemies[0].hp, 1000)
            self.assertEqual(game.enemies[0].burn, 0)

    def test_c3_and_c4_apply_a_double_dose(self):
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'burn-finisher')
        self.assertIs(finisher(game, 3), g.WHIRLWIND)
        self.assertAlmostEqual(game.enemies[0].burn, g.BURN_TIME * g.FINISHER_POTENCY, delta=0.2)
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'chill-finisher')
        finisher(game, 3)
        self.assertEqual(game.enemies[0].chill, g.FINISHER_POTENCY)

    def test_c3_finale_counts_as_a_finisher(self):
        self.assertIn(g.EVISCERATE_END, g.STRONG_FINISHERS)
        self.assertNotIn(g.HEAVY, g.STRONG_FINISHERS)
        self.assertNotIn(g.FROST_NOVA, g.STRONG_FINISHERS)

    def test_finisher_shock_reaches_twice_as_many(self):
        game = with_boons(armed(g.SWORD, [(3, 0)] + [(3 + i, 5) for i in range(6)]), 'shock-finisher')
        source = game.enemies[0]
        game._shock_from(source, g.Strike(g.WHIRLWIND), g.FINISHER_POTENCY)
        self.assertEqual(len(game.arcs), g.SHOCK_JUMPS * g.FINISHER_POTENCY)


class PoisonAndNature(unittest.TestCase):
    def test_poison_stacks_up_to_its_cap_and_ticks_per_stack(self):
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'poison-light')
        e = game.enemies[0]
        for _ in range(7):
            game._apply_poison(e)
        self.assertEqual(e.poison, g.POISON_MAX)
        hp = e.hp
        run(game, g.POISON_TICK + DT)
        self.assertEqual(hp - e.hp, g.POISON_TICK_DAMAGE * g.POISON_MAX)

    def test_poison_wears_off(self):
        game = armed(g.SWORD, [(3, 0)])
        e = game.enemies[0]
        game._apply_poison(e, 2)
        run(game, g.POISON_TIME + 0.1)
        self.assertEqual(e.poison, 0)

    def test_virulence_raises_the_cap(self):
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'poison-light', 'virulence')
        e = game.enemies[0]
        game._apply_poison(e, 20)
        self.assertEqual(e.poison, g.VIRULENCE_MAX)

    def test_light_hits_add_poison(self):
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'poison-light')
        game.request_attack('light')
        self.assertEqual(game.enemies[0].poison, 1)

    def test_roots_hold_foes_in_place_and_expose_them(self):
        game = with_boons(arena([(20, 0)]), 'nature-light')
        e = game.enemies[0]
        e.squad = None
        e.rooted = 1.0
        x, y = e.x, e.y
        run(game, 0.5)
        self.assertAlmostEqual(e.x, x, places=3)
        self.assertAlmostEqual(e.y, y, places=3)
        game = armed(g.SWORD, [(3, 0)])
        game.enemies[0].rooted = 1.0
        game.request_attack('light')
        self.assertEqual(1000 - game.enemies[0].hp, round(g.LIGHT_1.damage * g.ROOT_BONUS))

    def test_nature_hits_root_and_deep_roots_last_longer(self):
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'nature-light')
        game.request_attack('light')
        self.assertEqual(game.enemies[0].rooted, g.ROOT_TIME)
        game = with_boons(armed(g.SWORD, [(3, 0)]), 'nature-light', 'deep-roots')
        game.request_attack('light')
        self.assertEqual(game.enemies[0].rooted, g.DEEP_ROOTS_TIME)

    def test_blight_doubles_poison_ticks_on_rooted_foes(self):
        game = with_boons(armed(g.SWORD, [(3, 0), (-6, 0)]), 'poison-light', 'nature-light', 'blight')
        rooted, free = game.enemies
        for e in game.enemies:
            game._apply_poison(e, 1)
        rooted.rooted = 5.0
        run(game, 1.0 + DT)
        self.assertEqual(1000 - rooted.hp, 2 * (1000 - free.hp))

    def test_plague_spreads_poison_with_the_fire(self):
        game = with_boons(armed(g.SWORD, [(3, 0), (5, 0)]), 'burn-light', 'poison-light', 'plague')
        source, neighbour = game.enemies
        source.burn, source.poison = 3.0, 4
        game._status_damage(source, 10000)
        self.assertGreater(neighbour.burn, 0)
        self.assertEqual(neighbour.poison, 4)


class CriticalHits(unittest.TestCase):
    def setUp(self):
        self.saved = g.CRIT_CHANCE

    def tearDown(self):
        g.CRIT_CHANCE = self.saved

    def test_a_crit_doubles_the_hit(self):
        g.CRIT_CHANCE = 1.0
        game = armed(g.SWORD, [(3, 0)])
        game.request_attack('light')
        self.assertEqual(1000 - game.enemies[0].hp, g.LIGHT_1.damage * g.CRIT_DAMAGE)
        self.assertEqual(game.stats.crits, 1)

    def test_crits_land_at_about_the_base_rate_and_keen_eye_raises_it(self):
        g.CRIT_CHANCE = 0.05
        game = armed(g.SWORD, [])
        self.assertAlmostEqual(game.crit_chance, 0.05)
        with_boons(game, 'keen-eye')
        self.assertAlmostEqual(game.crit_chance, 0.05 + g.KEEN_EYE_CHANCE)
        hits = 0
        for _ in range(2000):
            e = place(game, g.INFANTRY, 3, 0)
            e.hp = e.max_hp = 1000
            game._hit(g.Strike(g.LIGHT_1), e, (1.0, 0.0))
            hits += 1000 - e.hp == g.LIGHT_1.damage * g.CRIT_DAMAGE
            game.enemies.remove(e)
        self.assertAlmostEqual(hits / 2000, 0.15, delta=0.03)

    def test_keen_eye_is_offered_without_any_status(self):
        self.assertEqual(g.BOONS_BY_KEY['keen-eye'].requires, ())


class Backstab(unittest.TestCase):
    def test_enemies_turn_gradually(self):
        game = arena([(5, 0)])
        e = game.enemies[0]
        e.facing = (1.0, 0.0)
        run(game, 0.1)
        self.assertGreater(e.facing[0], 0.5)
        run(game, 1.0)
        self.assertLess(e.facing[0], -0.9)

    def test_dagger_hits_from_behind_deal_double_and_pierce_armour(self):
        game = arena([])
        game.select_weapon(g.WEAPONS.index(g.DAGGERS))
        v = place(game, g.VETERAN, 3, 0)
        v.facing = (1.0, 0.0)
        v.state, v.windup = 'windup', 0.5
        game.request_attack('light')
        self.assertEqual(v.max_hp - v.hp, g.TWIN_SLASH.damage * g.BACKSTAB_DAMAGE)
        self.assertEqual(v.state, 'stagger')
        self.assertEqual(game.stats.backstabs, 1)

    def test_no_backstab_from_the_front_or_with_other_weapons(self):
        for weapon, facing in ((g.DAGGERS, (-1.0, 0.0)), (g.SWORD, (1.0, 0.0))):
            game = armed(weapon, [(3, 0)])
            game.enemies[0].facing = facing
            game.request_attack('light')
            self.assertEqual(game.stats.backstabs, 0)

    def test_ambush_blinks_behind_the_target_and_stabs_its_back(self):
        game = armed(g.DAGGERS, [(10, 0), (-6, 0)])
        target = game.enemies[0]
        target.facing = (-1.0, 0.0)
        p = game.player
        game.request_attack('heavy')
        run(game, g.AMBUSH.startup + DT)
        self.assertGreater(p.x, target.x)
        self.assertEqual(target.hp, 1000 - g.AMBUSH.damage * g.BACKSTAB_DAMAGE)
        self.assertEqual(game.enemies[1].hp, 1000)

    def test_commander_takes_backstab_damage_but_is_not_staggered(self):
        game = arena([])
        game.select_weapon(g.WEAPONS.index(g.DAGGERS))
        boss = place(game, g.COMMANDER, 3, 0)
        boss.facing = (1.0, 0.0)
        game.request_attack('light')
        self.assertEqual(boss.max_hp - boss.hp, g.TWIN_SLASH.damage * g.BACKSTAB_DAMAGE)
        self.assertNotEqual(boss.state, 'stagger')


class Weapons(unittest.TestCase):
    def test_finales_strike_with_their_own_power(self):
        game = armed(g.SWORD, [(25, 10)])
        game.player.meter = 100
        game.request_attack('musou')
        wait_until_ready(game)
        e = game.enemies[0]
        self.assertEqual(1000 - e.hp, g.FINAL_CUT.damage)

    def test_switching_waits_for_attack_to_finish(self):
        game = arena([(30, 0)])
        game.request_attack('heavy')
        game.select_weapon(1)
        self.assertIs(game.player.weapon, g.SWORD)
        self.assertIs(game.pending_weapon, g.SPEAR)
        wait_until_ready(game)
        game.update(DT)
        self.assertIs(game.player.weapon, g.SPEAR)
        self.assertEqual(game.player.combo_stage, 0)

    def test_spear_thrust_is_long_and_thin(self):
        game = armed(g.SPEAR, [(3, 0), (9, 0), (4, 2), (4, -2)])
        game.request_attack('light')
        self.assertEqual([e.hp < 1000 for e in game.enemies], [True, True, False, False])
        self.assertGreater(g.THRUST.reach, g.LIGHT_1.reach)

    def test_spear_combo_has_three_stages_and_lunges(self):
        game = armed(g.SPEAR, [(40, 0)])
        start = game.player.x
        for expected in (g.THRUST, g.THRUST, g.LUNGE):
            game.request_attack('light')
            for _ in range(g.FPS):
                if game.player.current is expected and game.player.startup <= 0:
                    break
                game.update(DT)
            self.assertIs(game.player.current, expected)
            wait_until_ready(game)
        self.assertGreater(game.player.x - start, g.LUNGE.dash - 0.5)
        game.request_attack('light')
        self.assertIs(game.player.current, g.THRUST, 'a full chain starts over')

    def test_axe_hits_wider_and_harder(self):
        game = armed(g.AXE, [(4, 0), (3, 4), (3, -4)])
        game.request_attack('light')
        run(game, g.CHOP.startup + DT)
        self.assertEqual(game.last_result.hits, 3)
        self.assertGreater(g.CHOP.damage, g.LIGHT_1.damage)
        self.assertGreater(g.CHOP.knockback, g.LIGHT_1.knockback)
        self.assertGreater(g.CHOP.recovery, g.LIGHT_1.recovery)
        self.assertGreater(g.CLEAVE.half_angle, g.LIGHT_2.half_angle)

    def test_heavy_after_n_lights_picks_finisher_n(self):
        for weapon in g.WEAPONS:
            self.assertEqual(len(weapon.finishers), len(weapon.lights) + 1)
            for n, finisher in enumerate(weapon.finishers):
                game = armed(weapon, [(40, 0)])
                for _ in range(n):
                    game.request_attack('light')
                    wait_until_ready(game)
                self.assertIs(game.next_finisher(), finisher)
                game.request_attack('heavy')
                self.assertIs(game.player.current, finisher, f'{weapon.name} C{n + 1}')
                self.assertEqual(game.player.combo_stage, 0)

    def test_finisher_window_expires(self):
        game = armed(g.SWORD, [(40, 0)])
        game.request_attack('light')
        wait_until_ready(game)
        run(game, g.COMBO_WINDOW + 0.1)
        game.request_attack('heavy')
        self.assertIs(game.player.current, g.HEAVY)

    def test_multi_hit_finisher_hits_repeatedly_and_logs_once(self):
        game = armed(g.SWORD, [(4, 0)])
        game.player.combo_stage, game.player.combo_timer = 3, 1.0
        game.request_attack('heavy')
        self.assertIs(game.player.current, g.WHIRLWIND)
        wait_until_ready(game)
        self.assertEqual(game.last_result.hits, g.WHIRLWIND.repeat)
        self.assertEqual(game.stats.attacks, 1)
        self.assertEqual(1000 - game.enemies[0].hp, g.WHIRLWIND.damage * g.WHIRLWIND.repeat)

    def test_dash_strike_hits_along_its_path(self):
        game = armed(g.SWORD, [(3, 0), (6, 0), (6, 8)])
        start = game.player.x
        game.player.combo_stage, game.player.combo_timer = 2, 1.0
        game.request_attack('heavy')
        wait_until_ready(game)
        self.assertAlmostEqual(game.player.x - start, g.DASH_STRIKE.dash)
        self.assertEqual([e.hp < 1000 for e in game.enemies], [True, True, False])

    def test_backstep_shot_retreats(self):
        game = armed(g.BOW, [(5, 0)])
        start = game.player.x
        game.player.combo_stage, game.player.combo_timer = 1, 1.0
        game.request_attack('heavy')
        run(game, 1.0)
        self.assertAlmostEqual(start - game.player.x, -g.BACKSTEP_SHOT.dash)
        self.assertLess(game.enemies[0].hp, 1000)

    def test_arrow_flies_and_pierces_a_column(self):
        game = armed(g.BOW, [(20, 0), (24, 0), (24, 4)])
        game.request_attack('light')
        self.assertEqual(len(game.projectiles), 1)
        self.assertEqual(game.enemies[0].hp, 1000, 'arrow should take time to arrive')
        run(game, 1.0)
        self.assertEqual(game.projectiles, [])
        self.assertEqual([e.hp for e in game.enemies], [1000 - g.SHOT.damage] * 2 + [1000])
        self.assertEqual(game.last_result.hits, 2)

    def test_power_shot_is_a_wide_piercing_bolt(self):
        game = armed(g.BOW, [(20, 0), (24, 0), (24, 2), (24, 6)])
        game.request_attack('heavy')
        run(game, 1.2)
        self.assertEqual([e.hp < 1000 for e in game.enemies], [True, True, True, False])

    def test_arrow_storm_hits_all_around(self):
        game = armed(g.BOW, [(8, 0), (-8, 0), (0, 10), (0, -10), (6, 6)])
        game.player.meter = 100
        game.request_attack('musou')
        run(game, 1.5)
        self.assertTrue(all(e.hp < 1000 for e in game.enemies))
        self.assertEqual(game.stats.musou_used, 1)
        self.assertEqual(game.last_result.name, 'ARROW STORM')

    def test_arrow_storm_volleys_spiral(self):
        game = armed(g.BOW, [])
        game.player.meter = 100
        game.request_attack('musou')
        first = {round(math.atan2(a.dy, a.dx), 3) for a in game.projectiles}
        run(game, g.ARROW_STORM.interval + DT)
        second = {round(math.atan2(a.dy, a.dx), 3) for a in game.projectiles} - first
        self.assertEqual(len(first), g.ARROW_STORM.arrows)
        self.assertEqual(len(second), g.ARROW_STORM.arrows)

    def test_every_musou_is_different(self):
        shapes = {(w.musou.shape, w.musou.dash > 0, w.musou.rays, w.musou.finale is not None) for w in g.WEAPONS}
        self.assertEqual(len(shapes), len(g.WEAPONS))

    def test_thousand_cuts_dashes_where_you_aim_then_bursts(self):
        game = armed(g.SWORD, [(-12, 0)])
        p = game.player
        x0, y0 = p.x, p.y
        p.meter = 100
        game.request_attack('musou')
        self.assertAlmostEqual(p.x - x0, g.THOUSAND_CUTS.dash)
        game.set_aim((0, 1))
        run(game, g.THOUSAND_CUTS.interval + DT)
        self.assertGreater(p.y - y0, g.THOUSAND_CUTS.dash - 0.1)
        run(game, g.duration(g.THOUSAND_CUTS))
        self.assertTrue(any(fx.spec is g.FINAL_CUT for fx in game.effects) or game.last_result.name == 'THOUSAND CUTS')
        self.assertGreater(p.invulnerable, 0)

    def test_dragon_charge_crosses_the_room_twice(self):
        game = armed(g.SPEAR, [(-7, 0), (1, 0), (9, 8)])
        p = game.player
        p.x -= 15
        x0 = p.x
        p.meter = 100
        game.request_attack('musou')
        self.assertEqual([e.hp < 1000 for e in game.enemies], [True, True, False])
        self.assertAlmostEqual(p.x - x0, g.DRAGON_CHARGE.dash)
        game.set_aim((0, 1))
        run(game, g.duration(g.DRAGON_CHARGE))
        self.assertTrue(all(e.hp < 1000 for e in game.enemies))

    def test_earthsplitter_strikes_in_a_star(self):
        game = armed(g.AXE, [(15, 0), (-15, 0), (0, 16), (0, -16), (10, 10), (12, 4)])
        game.player.meter = 100
        game.request_attack('musou')
        self.assertEqual([e.hp < 1000 for e in game.enemies], [True] * 5 + [False])
        self.assertEqual(sum(fx.spec is g.EARTHSPLITTER for fx in game.effects), 8)

    def test_daggers_cut_twice_per_light(self):
        game = armed(g.DAGGERS, [(3, 0)])
        game.request_attack('light')
        run(game, g.TWIN_SLASH.interval + DT)
        self.assertEqual(game.enemies[0].hp, 1000 - 2 * g.TWIN_SLASH.damage)

    def test_dagger_lights_cannot_interrupt_veterans(self):
        game = arena([])
        game.select_weapon(g.WEAPONS.index(g.DAGGERS))
        v = place(game, g.VETERAN, 3, 0)
        v.state, v.windup = 'windup', 0.5
        game.request_attack('light')
        run(game, 0.1)
        self.assertEqual(v.state, 'windup')
        self.assertLess(v.hp, v.max_hp)

    def test_shadow_storm_carries_you_through_the_crowd(self):
        game = armed(g.DAGGERS, [(10, 0), (20, 0), (0, 20)])
        start = game.player.x
        game.player.meter = 100
        game.request_attack('musou')
        wait_until_ready(game)
        self.assertAlmostEqual(game.player.x - start, g.SHADOW_STORM.dash * g.SHADOW_STORM.repeat, delta=0.01)
        self.assertEqual([e.hp < 1000 for e in game.enemies], [True, True, False])

    def test_spells_land_ahead_of_you_not_around_you(self):
        game = armed(g.MAGIC, [(2, 0), (g.METEOR.offset, 0), (-g.METEOR.offset, 0)])
        game.request_attack('heavy')
        wait_until_ready(game)
        self.assertEqual([e.hp < 1000 for e in game.enemies], [False, True, False])

    def test_meteor_is_telegraphed_before_it_lands(self):
        game = armed(g.MAGIC, [(g.METEOR.offset, 0)])
        game.request_attack('heavy')
        run(game, g.METEOR.startup - 0.1)
        self.assertEqual(game.enemies[0].hp, 1000)
        run(game, 0.2)
        self.assertLess(game.enemies[0].hp, 1000)

    def test_frost_nova_freezes_veterans_but_not_the_commander(self):
        game = arena([])
        game.select_weapon(g.WEAPONS.index(g.MAGIC))
        v = place(game, g.VETERAN, 3, 0)
        boss = place(game, g.COMMANDER, -4, 0)
        v.hp = v.max_hp = boss.hp = boss.max_hp = 1000
        game.player.combo_stage, game.player.combo_timer = 1, 1.0
        game.request_attack('heavy')
        run(game, g.FROST_NOVA.startup + DT)
        self.assertEqual(v.state, 'stagger')
        self.assertNotEqual(boss.state, 'stagger')

    def test_cataclysm_rains_a_spiral_of_meteors_then_a_blast(self):
        game = armed(g.MAGIC, [(11, 0), (-11, 0), (5.5, 9.5), (0, -3)])
        game.player.meter = 100
        game.request_attack('musou')
        self.assertEqual(sum(fx.spec is g.CATACLYSM for fx in game.effects), 6)
        self.assertEqual([e.hp < 1000 for e in game.enemies], [True, True, True, False])
        first = {(round(fx.x), round(fx.y)) for fx in game.effects if fx.spec is g.CATACLYSM}
        run(game, g.CATACLYSM.interval + DT)
        second = {(round(fx.x), round(fx.y)) for fx in game.effects if fx.spec is g.CATACLYSM} - first
        self.assertEqual(len(second), 6)
        wait_until_ready(game)
        self.assertTrue(game.enemies[3].hp < 1000)

    def test_every_weapon_can_clear_a_chamber(self):
        for weapon in g.WEAPONS:
            game = battle(seed=2)
            game.select_weapon(g.WEAPONS.index(weapon))
            game.player.invulnerable = 1e9
            for frame in range(120 * g.FPS):
                if game.room.claimed:
                    break
                p = game.player
                target = min(game.alive_enemies(), key=lambda e: math.hypot(e.x - p.x, e.y - p.y), default=None)
                if target and frame % 3 == 0:
                    dx, dy = target.x - p.x, (target.y - p.y) / ASPECT
                    toward = (round(dx / max(abs(dx), abs(dy), 1e-9)), round(dy / max(abs(dx), abs(dy), 1e-9)))
                    game.set_aim(toward)
                    game.set_move((0, 0) if math.hypot(dx, dy) < 3 else toward)
                    game.request_attack('musou' if p.meter >= 100 else 'heavy' if frame % 30 == 0 else 'light')
                game.update(DT)
            self.assertTrue(game.room.claimed, f'{weapon.name} could not clear a chamber')

class Input(unittest.TestCase):
    def test_diagonal_aim_chord(self):
        h = InputHandler()
        up, right = curses.KEY_UP, curses.KEY_RIGHT
        self.assertEqual(h.feed(up, 0.0), [('aim', (0, -1))])
        self.assertEqual(h.feed(right, 0.05), [('aim', (1, -1))])
        # terminal auto-repeat of the last key must not undo the diagonal
        self.assertEqual(h.feed(right, 0.5), [])
        self.assertEqual(h.feed(right, 2.0), [('aim', (1, 0))])

    def test_number_keys_pick_weapons(self):
        h = InputHandler()
        self.assertEqual(h.feed(ord('3'), 0.0), [('weapon', 2)])
        self.assertEqual(h.feed(ord('6'), 0.0), [('weapon', 5)])

    def test_letter_keys_do_not_aim(self):
        h = InputHandler()
        for key in 'ijkl':
            self.assertEqual(h.feed(ord(key), 0.0), [])

    def test_held_diagonal_movement(self):
        h = InputHandler()
        t = 0.0
        h.feed(ord('w'), t)
        h.feed(ord('d'), t + 0.02)
        # only 'd' auto-repeats while both are held
        for t in (0.52, 0.55, 0.58, 0.61):
            h.feed(ord('d'), t)
        self.assertEqual(h.move_vector(0.62), (1, -1))
        self.assertEqual(h.move_vector(1.0), (0, 0))

    def test_tap_after_hold_does_not_stick(self):
        h = InputHandler()
        for i in range(40):
            h.feed(ord('d'), i * 0.03)
        h.feed(ord('w'), 1.0)
        for i in range(10):
            h.feed(ord('d'), 1.2 + i * 0.03)
        self.assertEqual(h.move_vector(1.48), (1, 0))


if __name__ == '__main__':
    unittest.main()


from musou import run as rn  # noqa: E402


def won(game):
    game.state = 'victory'
    return game


class RunMap(unittest.TestCase):
    def test_floors_climb_to_a_single_boss(self):
        for seed in range(20):
            run = rn.Run(seed)
            self.assertEqual(len(run.floors), rn.FLOORS)
            self.assertEqual([n.kind for n in run.floors[-1]], [rn.BOSS])
            self.assertTrue(all(n.kind == rn.BATTLE for n in run.floors[0]))
            self.assertTrue(all(n.kind == rn.REST for n in run.floors[-2]))
            self.assertTrue(any(n.kind == rn.REST for n in run.floors[2]))

    def test_every_node_is_reachable_and_leads_on(self):
        for seed in range(20):
            run = rn.Run(seed)
            for lower, upper in zip(run.floors, run.floors[1:]):
                self.assertTrue(all(n.children for n in lower))
                self.assertEqual({c for n in lower for c in n.children}, set(upper))

    def test_paths_never_cross(self):
        for seed in range(50):
            run = rn.Run(seed)
            for lower in run.floors[:-1]:
                edges = [(n.index, c.index) for n in lower for c in n.children]
                for a, b in edges:
                    for c, d in edges:
                        self.assertFalse(a < c and b > d, f'seed {seed}: {(a, b)} crosses {(c, d)}')

    def test_paths_branch_somewhere(self):
        branching = sum(any(len(n.children) > 1 for floor in rn.Run(s).floors for n in floor) for s in range(20))
        self.assertEqual(branching, 20)

    def test_node_missions_follow_their_kind(self):
        run = rn.Run(1)
        nodes = [n for floor in run.floors for n in floor]
        boss = nodes[-1].mission()
        self.assertTrue(boss.warlord)
        self.assertEqual((boss.cols, boss.rows), (3, 3))
        for n in nodes:
            if n.kind == rn.ELITE:
                self.assertGreater(n.mission().veteran_scale, 1)
                self.assertIn(n.board, rn.ELITE_BOARDS)
            if n.kind == rn.BATTLE:
                self.assertEqual(n.mission().time_limit, rn.BATTLE_TIME)
                self.assertIn(n.reward, g.STATUSES)


class RunFlow(unittest.TestCase):
    def started(self, seed=1):
        run = rn.Run(seed)
        self.assertEqual(run.state, 'reward')
        run.pick(0)
        self.assertEqual(run.state, 'map')
        return run

    def test_a_run_opens_with_a_starting_boon(self):
        run = self.started()
        self.assertEqual(len(run.boons), 1)

    def test_only_connected_nodes_can_be_chosen(self):
        run = self.started()
        run.choose(0)
        first = run.path[-1]
        run.finish(won(run.start(60, 24)))
        run.pick(0)
        self.assertEqual(run.choices(), first.children)

    def test_the_mission_carries_the_runs_hp_boons_and_army(self):
        run = self.started()
        run.hp, run.allies, run.captains = 55, 10, 2
        run.choose(0)
        game = run.start(60, 24)
        self.assertEqual(game.player.hp, 55)
        self.assertEqual(game.boons, run.boons)
        self.assertEqual((game.reserve, game.captains_spare), (10, 2))
        self.assertEqual(game.state, 'playing')

    def test_winning_carries_back_hp_and_survivors_then_offers_the_nodes_boon(self):
        run = self.started()
        run.choose(0)
        node = run.node
        game = run.start(60, 24)
        game.player.hp = 70
        game.reserve = 20
        game.allies = [Enemy(10, 10, game.rng, kind=g.ALLY)]
        game.rooms[(0, 0)].captain = Enemy(10, 10, game.rng, kind=g.CAPTAIN)
        run.finish(won(game))
        self.assertEqual(run.hp, 70)
        self.assertEqual(run.allies, 21)
        self.assertEqual(run.captains, game.captains_spare + 1)
        self.assertEqual(run.state, 'reward')
        favoured = [b for b in run.offer if node.reward in (b.status, *b.requires)]
        self.assertEqual(len(favoured), len(run.offer))

    def test_elites_also_give_a_captain(self):
        run = self.started()
        node = run.floors[1][0]
        node.kind = rn.ELITE
        node.board = (3, 2)
        run.path, run.node = [run.floors[0][0], node], node
        game = run.start(60, 24)
        run.finish(won(game))
        self.assertEqual(run.captains, game.captains_spare + rn.ELITE_CAPTAINS)

    def test_losing_a_mission_ends_the_run(self):
        run = self.started()
        run.choose(0)
        game = run.start(60, 24)
        game.state = 'timeout'
        run.finish(game)
        self.assertEqual(run.state, 'lost')
        self.assertIs(run.lost_to, run.path[-1])

    def test_rest_heals_or_recruits(self):
        run = self.started()
        rest = rn.Node(2, 0, rn.REST)
        run.path = [run.floors[0][0], run.floors[1][0]]
        run.path[-1].children = [rest]
        run.hp = 30
        run.choose(0)
        self.assertEqual(run.state, 'reward')
        run.pick(0)
        self.assertEqual(run.hp, 30 + rn.REST_HEAL)
        self.assertEqual(run.state, 'map')
        allies, captains = run.allies, run.captains
        run.path[-1].children = [rest]
        run.path.pop()
        run.choose(0)
        run.pick(1)
        self.assertEqual((run.allies, run.captains), (allies + rn.RECRUIT_ALLIES, captains + 1))

    def test_beating_the_boss_wins_the_run(self):
        run = self.started()
        boss = run.floors[-1][0]
        run.path, run.node = run.floors[0][:1] + [boss], boss
        game = run.start(60, 24)
        self.assertIsNotNone(game.warlord_room)
        run.finish(won(game))
        self.assertEqual(run.state, 'won')


class Warlord(unittest.TestCase):
    def test_the_farthest_chamber_holds_a_warlord(self):
        game = Game(60, 24, seed=1, mission=g.Mission(warlord=True, layout=g.CLASSIC_LAYOUT))
        self.assertEqual(game.warlord_room, (2, 2))
        game.enter_room((2, 2))
        boss = game.commander()
        self.assertTrue(boss.warlord)
        self.assertEqual(boss.max_hp, g.COMMANDER.hp * g.WARLORD_HP)
        game.enter_room((1, 0))
        self.assertFalse(game.commander().warlord)

    def test_elite_missions_field_more_veterans(self):
        game = Game(60, 24, seed=1, mission=g.Mission(veteran_scale=1.5, layout=g.CLASSIC_LAYOUT))
        game.enter_room((1, 0))
        self.assertEqual(sum(e.kind is g.VETERAN for e in game.enemies), round(g.INITIAL_VETERANS * 1.5))


class RunOverrides(unittest.TestCase):
    def test_board_override_shrinks_every_fight_including_the_boss(self):
        run = rn.Run(1, board=(2, 1))
        fights = [n for floor in run.floors for n in floor if n.kind != rn.REST]
        for n in fights:
            m = n.mission(run.board, run.garrison)
            self.assertEqual((m.cols, m.rows), (2, 1))
            self.assertTrue(run.summary(n)[0].startswith('2x1'))
        boss = run.floors[-1][0]
        run.pick(0)
        run.path, run.node = run.floors[0][:1] + [boss], boss
        game = run.start(60, 24)
        self.assertEqual(game.chambers_total, 1)
        self.assertEqual(game.warlord_room, (0, 0))

    def test_garrison_override_keeps_each_fights_other_settings(self):
        run = rn.Run(1, garrison=8)
        node = run.floors[0][0]
        m = node.mission(run.board, run.garrison)
        self.assertEqual(m.garrison, 8)
        self.assertEqual((m.cols, m.rows), node.board)
        self.assertEqual(m.time_limit, rn.BATTLE_TIME)

    def test_without_overrides_fights_keep_their_own_boards(self):
        run = rn.Run(1)
        node = run.floors[0][0]
        self.assertEqual(node.mission(run.board, run.garrison), node.mission())


class Weaknesses(unittest.TestCase):
    def light_damage(self, weapon, traits=(), facing=(-1.0, 0.0)):
        game = armed(weapon, [(3, 0)])
        e = game.enemies[0]
        e.traits, e.facing = traits, facing
        game.request_attack('light')
        run(game, 0.6)
        return 1000 - e.hp, game

    def test_each_weapon_deals_half_damage_to_the_trait_that_counters_it(self):
        for weapon in g.WEAPONS:
            trait = g.WEAKNESS[weapon.name]
            plain, _ = self.light_damage(weapon)
            resisted, game = self.light_damage(weapon, (trait,))
            self.assertGreater(plain, 0, weapon.name)
            self.assertAlmostEqual(resisted, plain * g.RESIST_DAMAGE, delta=1, msg=weapon.name)
            self.assertEqual(game.stats.resisted, 1 if weapon is not g.DAGGERS else 2)
            other = next(t for t in g.TRAITS if t != trait)
            self.assertEqual(self.light_damage(weapon, (other,))[0], plain, weapon.name)

    def test_weapon_usage_is_tallied_by_damage_dealt(self):
        _, game = self.light_damage(g.AXE)
        game.select_weapon(g.WEAPONS.index(g.BOW))
        wait_until_ready(game)
        game.request_attack('light')
        run(game, 0.6)
        self.assertEqual(set(game.usage), {'Axe', 'Bow'})
        self.assertEqual(sum(game.usage.values()), game.stats.damage_dealt)

    def test_resisted_hits_do_not_stagger(self):
        game = armed(g.AXE, [(3, 0)])
        e = game.enemies[0]
        e.traits = ('nimble',)
        game.request_attack('light')
        run(game, g.CHOP.startup + DT)
        self.assertNotEqual(e.state, 'stagger')

    def test_shields_only_turn_arrows_from_the_front(self):
        front, _ = self.light_damage(g.BOW, ('shielded',), facing=(-1.0, 0.0))
        back, _ = self.light_damage(g.BOW, ('shielded',), facing=(1.0, 0.0))
        self.assertEqual(back, g.SHOT.damage)
        self.assertEqual(front, round(g.SHOT.damage * g.RESIST_DAMAGE))

    def test_watchful_foes_cannot_be_backstabbed(self):
        damage, game = self.light_damage(g.DAGGERS, ('watchful',), facing=(1.0, 0.0))
        self.assertEqual(game.stats.backstabs, 0)
        self.assertEqual(damage, 2 * round(g.TWIN_SLASH.damage * g.RESIST_DAMAGE))

    def test_counter_traits_target_the_favourite_weapons(self):
        rng = g.random.Random(1)
        usage = {'Sword': 10, 'Axe': 100, 'Bow': 50, 'Magic': 0}
        self.assertEqual(g.counter_traits(usage, 2, rng), ('nimble', 'shielded'))
        traits = g.counter_traits({'Magic': 5}, 3, rng)
        self.assertEqual(traits[0], 'warded')
        self.assertEqual(len(set(traits)), 3)

    def test_a_chamber_can_drill_its_commander_and_veterans_against_one_weapon(self):
        g.TRAIT_CHANCE = 1.0
        try:
            game = battle(seed=3)
        finally:
            g.TRAIT_CHANCE = 0.0
        traits = game.room.traits
        self.assertEqual(len(traits), 1)
        for e in game.enemies:
            self.assertEqual(e.traits, traits if e.kind in (g.VETERAN, g.COMMANDER) else ())
        run(game, 0.1)
        reinforcements = game._raise_squad(10, 10, 20, 5, 'ring')
        self.assertTrue(all(e.traits == traits for e in reinforcements if e.kind is g.VETERAN))


def fled(game, boss, seconds=20):
    game.player.invulnerable = 1e9
    for _ in range(int(seconds * g.FPS)):
        game.update(DT)
        if not boss.alive or boss not in game.enemies:
            return
    raise AssertionError('the Commander never got away')


class Flight(unittest.TestCase):
    def setUp(self):
        g.FLEE_CHANCE = g.NEMESIS_FLEE_CHANCE = 1.0

    def tearDown(self):
        g.FLEE_CHANCE = g.NEMESIS_FLEE_CHANCE = 0.0

    def test_a_badly_hurt_commander_runs_for_a_door_and_escapes(self):
        game = battle()
        boss = game.commander()
        boss.hp = round(boss.max_hp * 0.25)
        game.update(DT)
        self.assertIn(boss.fleeing, game.doors())
        fled(game, boss)
        self.assertIsNone(game.commander())
        self.assertEqual(game.stats.escaped, 1)
        self.assertEqual(game.stats.commanders, 0)
        [n] = game.escaped
        self.assertEqual((n.rank, n.origin), (1, game.room.name))
        self.assertIn(n.name, g.NEMESIS_NAMES)
        self.assertFalse(game.has_commander(game.room))

    def test_it_heads_for_a_hostile_chamber_rather_than_one_of_yours(self):
        game = battle(room=(1, 0))
        claim(game, (0, 0))
        boss = game.commander()
        boss.hp = 1
        game.update(DT)
        self.assertNotEqual(boss.fleeing, 'W')

    def test_a_commander_that_keeps_its_nerve_fights_on(self):
        g.FLEE_CHANCE = 0.0
        game = battle()
        boss = game.commander()
        boss.hp = 1
        game.update(DT)
        self.assertIsNone(boss.fleeing)
        self.assertEqual(boss.flee_at, [])

    def test_cutting_it_down_before_it_escapes_kills_it(self):
        game = battle()
        boss = game.commander()
        boss.hp = round(boss.max_hp * 0.25)
        game.update(DT)
        boss.hp = 1
        game._status_damage(boss, 5)
        self.assertEqual(game.stats.commanders, 1)
        self.assertEqual(game.escaped, [])

    def test_leaving_the_room_lets_it_slip_away(self):
        game = Game(60, 24, mission=g.CLASSIC, seed=1)
        walk(game, (1, 0))
        boss = game.commander()
        boss.hp = 1
        game.update(DT)
        room = game.room
        walk(game, (-1, 0))
        self.assertEqual(game.room.name, 'Camp')
        self.assertEqual(len(game.escaped), 1)
        self.assertNotIn(boss, room.garrison)
        self.assertFalse(game.has_commander(room))


class Nemeses(unittest.TestCase):
    def setUp(self):
        g.FLEE_CHANCE = g.NEMESIS_FLEE_CHANCE = 1.0

    def tearDown(self):
        g.FLEE_CHANCE = g.NEMESIS_FLEE_CHANCE = 0.0

    def nemesis_game(self, rank=1, usage=None):
        n = g.Nemesis('Brask', rank=rank, origin='North Gate')
        game = Game(60, 24, seed=1, mission=g.Mission(layout=g.CLASSIC_LAYOUT, nemeses=(n,)))
        game.usage = usage or {}
        [pos] = [pos for pos, r in game.rooms.items() if r.nemesis is n]
        game.enter_room(pos)
        game.support_timer = math.inf
        return game, n

    def test_a_nemesis_returns_tougher_and_drilled_against_your_favourite_weapons(self):
        game, n = self.nemesis_game(rank=2, usage={'Spear': 300, 'Sword': 500, 'Bow': 20})
        boss = game.commander()
        self.assertIs(boss.nemesis, n)
        self.assertEqual(boss.max_hp, round(g.COMMANDER.hp * (1 + 2 * g.NEMESIS_HP)))
        self.assertEqual(n.traits, ('plated', 'parrying'))
        self.assertEqual(boss.traits, n.traits)
        self.assertTrue(all(e.traits == n.traits for e in game.enemies if e.kind is g.VETERAN))
        self.assertEqual(n.title, 'Brask the Ironclad')
        self.assertTrue(any('Brask the Ironclad' in text for text, _ in game.log))

    def test_slaying_a_nemesis_fills_the_musou_meter(self):
        game, n = self.nemesis_game()
        boss = game.commander()
        boss.hp = 1
        game._status_damage(boss, 5)
        self.assertEqual(game.slain, [n])
        self.assertEqual(game.player.meter, 100)
        self.assertEqual(game.stats.nemeses_slain, 1)

    def test_a_nemesis_that_escapes_again_ranks_up(self):
        game, n = self.nemesis_game(rank=1)
        boss = game.commander()
        boss.hp = round(boss.max_hp * 0.2)
        fled(game, boss)
        self.assertEqual(game.escaped, [n])
        self.assertEqual(n.rank, 2)
        self.assertEqual(n.origin, game.room.name)

    def test_a_top_rank_nemesis_fights_to_the_death(self):
        game, n = self.nemesis_game(rank=g.NEMESIS_MAX_RANK)
        boss = game.commander()
        boss.hp = 1
        game.update(DT)
        self.assertIsNone(boss.fleeing)


class WarlordRetreat(unittest.TestCase):
    def test_the_warlord_falls_back_to_a_hostile_chamber_with_its_wounds(self):
        game = Game(60, 24, seed=1, mission=g.Mission(warlord=True, layout=g.CLASSIC_LAYOUT))
        game.enter_room((2, 2))
        game.support_timer = math.inf
        boss = game.commander()
        boss.hp = round(boss.max_hp * 0.5)
        game.update(DT)
        self.assertIn(boss.fleeing, ('N', 'W'))
        dest = game.neighbour(boss.fleeing)
        fled(game, boss)
        self.assertEqual(game.warlord_room, (dest.gx, dest.gy))
        self.assertIsNone(game.commander())
        hp = boss.hp
        game.enter_room((dest.gx, dest.gy))
        self.assertIs(game.commander(), boss)
        self.assertEqual(boss.hp, hp)
        self.assertEqual(sum(e.kind is g.COMMANDER for e in game.enemies), 1)
        self.assertEqual(boss.flee_at, [g.WARLORD_RETREATS[1]])

    def test_it_joins_a_garrison_you_have_already_met(self):
        game = Game(60, 24, seed=1, mission=g.Mission(warlord=True, layout=g.CLASSIC_LAYOUT))
        game.enter_room((1, 2))
        game.enter_room((2, 2))
        game.rooms[(2, 1)].claimed = True
        boss = game.commander()
        boss.hp = round(boss.max_hp * 0.5)
        game.update(DT)
        self.assertEqual(boss.fleeing, 'W')
        fled(game, boss)
        garrison = game.rooms[(1, 2)].garrison
        self.assertEqual([e for e in garrison if e.kind is g.COMMANDER], [boss])

    def test_with_nowhere_to_go_it_stands_its_ground(self):
        game = Game(60, 24, seed=1, mission=g.Mission(warlord=True, layout=g.CLASSIC_LAYOUT))
        claim(game, (2, 1), (1, 2))
        game.enter_room((2, 2))
        boss = game.commander()
        boss.hp = round(boss.max_hp * 0.5)
        game.update(DT)
        self.assertIsNone(boss.fleeing)


class RunNemeses(unittest.TestCase):
    def test_escaped_commanders_hunt_you_through_the_run(self):
        run = rn.Run(1)
        run.pick(0)
        run.choose(0)
        game = run.start(60, 24)
        game.usage = {'Axe': 400}
        vesk = g.Nemesis('Vesk', origin='East Gate')
        game.escaped.append(vesk)
        run.finish(won(game))
        self.assertEqual(run.nemeses, [vesk])
        self.assertEqual(run.usage, {'Axe': 400})
        run.pick(0)
        run.choose(0)
        game = run.start(60, 24)
        self.assertEqual(game.mission.nemeses, (vesk,))
        self.assertEqual(game.usage, {'Axe': 400})
        self.assertEqual(sum(r.nemesis is vesk for r in game.rooms.values()), 1)
        game.slain.append(vesk)
        run.finish(won(game))
        self.assertEqual(run.nemeses, [])

    def test_a_name_already_at_large_is_not_reused(self):
        run = rn.Run(1)
        run.nemeses = [g.Nemesis('Vesk')]
        run.pick(0)
        run.choose(0)
        game = run.start(60, 24)
        game.mission.nemeses[0].rank = 2
        twin = g.Nemesis('Vesk')
        game.escaped.append(twin)
        run.finish(won(game))
        self.assertEqual(len(run.nemeses), 2)
        self.assertNotEqual(twin.name, 'Vesk')
