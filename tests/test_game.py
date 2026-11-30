import math
import time
import unittest

from musou import game as g
from musou.game import ASPECT, Game, Enemy
from musou.input import InputHandler

DT = 1.0 / g.FPS


def run(game, seconds):
    for _ in range(int(seconds * g.FPS)):
        game.update(DT)


def arena(positions, seed=1):
    """A game with enemies only at the given offsets (visual units) from the player."""
    game = Game(60, 24, seed=seed)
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
        game = Game(60, 24, seed=3)
        self.assertEqual(len(game.enemies), 30)
        for e in game.enemies:
            self.assertTrue(0 <= e.x <= game.max_x and 0 <= e.y <= game.max_y)

    def test_all_enemies_pursue(self):
        game = Game(60, 24, seed=3)
        game.player.invulnerable = 1e9
        p = game.player
        before = [math.hypot(e.x - p.x, e.y - p.y) for e in game.enemies]
        run(game, 3)
        after = [math.hypot(e.x - p.x, e.y - p.y) for e in game.enemies]
        closer = sum(1 for b, a in zip(before, after) if a < b - 3)
        self.assertEqual(closer, 30)

    def test_crowd_spreads_and_surrounds(self):
        game = Game(60, 24, seed=5)
        game.player.invulnerable = 1e9
        run(game, 8)
        p = game.player
        cells = {(int(e.x), int(e.y / ASPECT)) for e in game.enemies}
        self.assertGreaterEqual(len(cells), 28, 'enemies stacked into the same cells')
        octants = {int((math.atan2(e.y - p.y, e.x - p.x) + math.pi) / (math.pi / 4)) % 8
                   for e in game.enemies if math.hypot(e.x - p.x, e.y - p.y) < 8}
        self.assertGreaterEqual(len(octants), 7, f'not surrounded, octants={octants}')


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

    def test_two_stage_combo_and_reset(self):
        game = arena([(3, 0)])
        game.enemies[0].hp = 999
        game.request_attack('light')
        self.assertIs(game.player.current, g.LIGHT_1)
        self.assertEqual(game.player.combo_stage, 1)
        game.request_attack('light')  # buffered during recovery
        for _ in range(10):
            game.update(DT)
            if game.player.current is g.LIGHT_2:
                break
        self.assertIs(game.player.current, g.LIGHT_2)
        self.assertEqual(game.player.combo_stage, 2)
        wait_until_ready(game)
        game.update(DT)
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
        game = arena([(5, 0), (-12, 6), (0, -14), (14, 8), (30, 0)])
        game.request_attack('musou')
        self.assertIsNone(game.player.current)
        game.player.meter = 100
        game.request_attack('musou')
        self.assertIs(game.player.current, g.MUSOU)
        self.assertEqual(game.player.meter, 0)
        self.assertEqual(game.last_result.hits, 4)
        self.assertEqual(game.last_result.kills, 4)
        self.assertTrue(game.enemies[4].alive)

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
        game = Game(60, 24, seed=2)
        run(game, 120)
        self.assertEqual(game.state, 'gameover')
        self.assertEqual(game.player.hp, 0)

    def test_survives_long_enough_to_experiment(self):
        game = Game(60, 24, seed=2)
        run(game, 15)
        self.assertGreater(game.player.hp, 0)

    def test_attack_cap(self):
        game = Game(60, 24, seed=2)
        game.player.invulnerable = 1e9
        for _ in range(300):
            game.update(DT)
            self.assertLessEqual(sum(e.state == 'windup' for e in game.enemies), g.MAX_ATTACKERS)


class Simulation(unittest.TestCase):
    def test_update_is_fast(self):
        game = Game(60, 24, seed=1)
        game.player.invulnerable = 1e9
        start = time.perf_counter()
        run(game, 10)
        per_tick = (time.perf_counter() - start) / (10 * g.FPS)
        self.assertLess(per_tick, 0.005)

    def test_reinforcements_refill_the_field(self):
        game = Game(60, 24, seed=4)
        game.player.invulnerable = 1e9
        for e in game.enemies[:20]:
            e.alive = False
        game.update(DT)
        self.assertEqual(game.stats.wave, 1)
        self.assertTrue(game.reinforce_points)
        p = game.player
        for x, y in game.reinforce_points:
            self.assertGreaterEqual(math.hypot(x - p.x, y - p.y), 15)
        run(game, g.REINFORCE_WARNING + 0.1)
        self.assertEqual(game.stats.wave, 2)
        self.assertEqual(len(game.alive_enemies()), g.ENEMY_COUNT)
        self.assertFalse(game.reinforce_points)
        self.assertGreater(max(e.hp for e in game.enemies), g.ENEMY_HP)
        self.assertEqual(game.state, 'playing')

    def test_waves_are_endless_and_corpses_are_pruned(self):
        game = Game(60, 24, seed=4)
        game.player.invulnerable = 1e9
        for wave in range(2, 15):
            for e in game.alive_enemies():
                e.alive = False
            run(game, g.REINFORCE_WARNING + 0.2)
            self.assertEqual(game.stats.wave, wave)
        run(game, g.CORPSE_TIME + 0.5)
        self.assertEqual(len(game.enemies), g.ENEMY_COUNT)
        capped = round(g.ENEMY_HP * (1 + g.WAVE_HP_GROWTH * (g.WAVE_SCALE_CAP - 1)))
        self.assertTrue(all(e.hp == capped for e in game.enemies if e.kind is g.INFANTRY))
        self.assertLess(capped, g.MUSOU.damage)


def place(game, kind, dx, dy):
    p = game.player
    e = Enemy(p.x + dx, p.y + dy, game.rng, 1, kind)
    e.cooldown = 99
    game.enemies.append(e)
    return e


class EnemyTypes(unittest.TestCase):
    def test_initial_wave_has_veterans(self):
        game = Game(60, 24, seed=3)
        kinds = [e.kind for e in game.enemies]
        self.assertEqual(kinds.count(g.VETERAN), g.INITIAL_VETERANS)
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
        self.assertEqual(game.player.hp, 50 + g.COMMANDER_KILL_HEAL)

    def test_commander_arrives_on_schedule(self):
        game = Game(60, 24, seed=4)
        game.player.invulnerable = 1e9
        arrivals = []
        for wave in range(2, 12):
            for e in game.alive_enemies():
                e.alive = False
            run(game, g.REINFORCE_WARNING + 0.2)
            self.assertEqual(len(game.alive_enemies()), g.ENEMY_COUNT)
            if game.commander():
                arrivals.append(wave)
        self.assertEqual(arrivals, [2, 5, 8, 11])

    def test_bodies_do_not_overlap(self):
        game = Game(60, 24, seed=6)
        game.player.invulnerable = 1e9
        boss = place(game, g.COMMANDER, 12, 0)
        boss.cooldown = 0
        run(game, 6)
        for e in game.alive_enemies():
            if e is not boss:
                self.assertGreater(math.hypot(e.x - boss.x, e.y - boss.y),
                                   (g.COMMANDER.radius + e.kind.radius) * 0.8)


class Input(unittest.TestCase):
    def test_diagonal_aim_chord(self):
        h = InputHandler()
        self.assertEqual(h.feed(ord('i'), 0.0), [('aim', (0, -1))])
        self.assertEqual(h.feed(ord('l'), 0.05), [('aim', (1, -1))])
        # terminal auto-repeat of the last key must not undo the diagonal
        self.assertEqual(h.feed(ord('l'), 0.5), [])
        self.assertEqual(h.feed(ord('l'), 2.0), [('aim', (1, 0))])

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
