"""Entry point: python3 -m musou"""

import argparse
import os
import sys
import time

try:
    import curses
except ImportError:
    sys.exit('curses is unavailable. On Windows run: pip install windows-curses')

from .game import ALLY_RESERVE, CAPTAIN_RESERVE, ENEMY_COUNT, FPS, MAX_BOARD_SIDE, Game, Mission
from .input import InputHandler
from .render import Renderer, field_size
from .run import Run


def loop(scr, mission, seed, overrides):
    """Plays a run of missions, or the one `mission` when it is given. `overrides` (board, garrison) apply to
    every fight in a run."""
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    scr.nodelay(True)
    scr.keypad(True)
    renderer = Renderer(scr)
    handler = InputHandler()
    campaign = mission is None
    run = Run(seed, *overrides) if campaign else None
    game = None if campaign else Game(*field_size(*scr.getmaxyx()), seed, mission)

    dt = 1.0 / FPS
    next_tick = time.perf_counter()
    while True:
        now = time.perf_counter()
        while True:
            key = scr.getch()
            if key == -1:
                break
            if key == curses.KEY_RESIZE:
                curses.update_lines_cols()
                if game:
                    game.resize(*field_size(*scr.getmaxyx()))
                continue
            for action, value in handler.feed(key, now):
                if action == 'quit':
                    return
                if game is None:
                    if action == 'weapon' and run.state == 'map':
                        run.choose(value)
                        if run.state == 'mission':
                            game = run.start(*field_size(*scr.getmaxyx()))
                            handler = InputHandler()
                    elif action == 'weapon' and run.state == 'reward':
                        run.pick(value)
                    elif action == 'restart' and run.state in ('won', 'lost'):
                        run = Run(seed, *overrides)
                    continue
                if game.state == 'boon' and action != 'aim':
                    if action == 'weapon':
                        game.choose_boon(value)
                    continue
                if action == 'restart' and game.state != 'playing' and game.end_delay <= 0:
                    if campaign:
                        run.finish(game)
                        game = None
                    else:
                        game = Game(*field_size(*scr.getmaxyx()), seed, mission)
                    handler = InputHandler()
                elif action == 'weapon':
                    game.select_weapon(value)
                elif action == 'aim':
                    game.set_aim(value)
                elif action in ('light', 'heavy', 'musou'):
                    game.request_attack(action)

        if game:
            game.set_move(handler.move_vector(now))
            game.update(dt)
            footer = 'R restart    Q quit'
            if campaign:
                footer = 'R continue    Q quit' if game.state == 'victory' else 'R end the run    Q quit'
            renderer.draw(game, footer)
        else:
            renderer.draw_run(run)

        next_tick += dt
        delay = next_tick - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        else:
            next_tick = time.perf_counter()


def board_size(text):
    try:
        cols, rows = (int(n) for n in text.lower().split('x'))
    except ValueError:
        raise argparse.ArgumentTypeError('use COLSxROWS, e.g. 3x2')
    return cols, rows


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog='python3 -m musou', description='Musou combat prototype. Plays a run of '
                                     'missions up to a boss; --single plays one mission set up by the other options.')
    parser.add_argument('--single', action='store_true', help='play a single mission instead of a run')
    parser.add_argument('--board', type=board_size, metavar='COLSxROWS',
                        help=f'fortress size, up to {MAX_BOARD_SIDE}x{MAX_BOARD_SIDE} (default 3x3); in a run, '
                        'overrides every fight')
    parser.add_argument('--garrison', type=int,
                        help=f'soldiers plus Commander per chamber (default {ENEMY_COUNT}); in a run, '
                        'overrides every fight')
    parser.add_argument('--time', type=float, default=0.0, metavar='MINUTES',
                        help='mission time limit in minutes; 0 for none (default)')
    parser.add_argument('--allies', type=int, default=ALLY_RESERVE,
                        help=f'allied soldiers for the whole mission; the dead are not replaced (default {ALLY_RESERVE})')
    parser.add_argument('--captains', type=int, default=CAPTAIN_RESERVE,
                        help=f'allied captains for the whole mission (default {CAPTAIN_RESERVE})')
    parser.add_argument('--no-boons', action='store_true', help='play without boon choices')
    parser.add_argument('--seed', type=int, help='fix the map, layouts and spawns; restarts replay them')
    args = parser.parse_args(argv)
    try:
        mission = Mission(*(args.board or (3, 3)), garrison=args.garrison or ENEMY_COUNT,
                          time_limit=args.time * 60, allies=args.allies, captains=args.captains,
                          boons=not args.no_boons)
    except ValueError as e:
        parser.error(str(e))
    if not args.single:
        return None, args.seed, (args.board, args.garrison)
    return mission, args.seed, (None, None)


def main():
    mission, seed, overrides = parse_args()
    os.environ.setdefault('ESCDELAY', '25')
    curses.wrapper(loop, mission, seed, overrides)


if __name__ == '__main__':
    main()
