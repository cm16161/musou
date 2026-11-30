"""Entry point: python3 -m musou"""

import os
import sys
import time

try:
    import curses
except ImportError:
    sys.exit('curses is unavailable. On Windows run: pip install windows-curses')

from .game import FPS, Game
from .input import InputHandler
from .render import Renderer, field_size


def run(scr):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    scr.nodelay(True)
    scr.keypad(True)
    renderer = Renderer(scr)
    handler = InputHandler()
    game = Game(*field_size(*scr.getmaxyx()))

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
                game.resize(*field_size(*scr.getmaxyx()))
                continue
            for action, value in handler.feed(key, now):
                if action == 'quit':
                    return
                if action == 'restart' and game.state != 'playing' and game.end_delay <= 0:
                    game = Game(*field_size(*scr.getmaxyx()))
                    handler = InputHandler()
                elif action == 'weapon':
                    game.select_weapon(value)
                elif action == 'aim':
                    game.set_aim(value)
                elif action in ('light', 'heavy', 'musou'):
                    game.request_attack(action)

        game.set_move(handler.move_vector(now))
        game.update(dt)
        renderer.draw(game)

        next_tick += dt
        delay = next_tick - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        else:
            next_tick = time.perf_counter()


def main():
    os.environ.setdefault('ESCDELAY', '25')
    curses.wrapper(run)


if __name__ == '__main__':
    main()
