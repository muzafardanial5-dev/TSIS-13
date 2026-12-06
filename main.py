from __future__ import annotations

import sys
from pathlib import Path
import pygame

from persistence import load_leaderboard, load_settings, save_leaderboard, save_settings
from racer import RacerGame
from ui import GameUI


BASE_DIR = Path(__file__).resolve().parent
SETTINGS_PATH = BASE_DIR / "settings.json"
LEADERBOARD_PATH = BASE_DIR / "leaderboard.json"

WINDOW_WIDTH = 900
WINDOW_HEIGHT = 700
FPS = 60

STATE_MENU = "MENU"
STATE_NAME_INPUT = "NAME_INPUT"
STATE_PLAYING = "PLAYING"
STATE_GAME_OVER = "GAME_OVER"
STATE_LEADERBOARD = "LEADERBOARD"
STATE_SETTINGS = "SETTINGS"


def main() -> None:
    pygame.init()
    try:
        pygame.mixer.init()
    except pygame.error:
        # Если аудиоустройство недоступно, продолжаем работу без падения
        pass

    pygame.display.set_caption("TSIS 3: Arcade Racer")
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    clock = pygame.time.Clock()

    settings = load_settings(SETTINGS_PATH)
    leaderboard = load_leaderboard(LEADERBOARD_PATH)

    ui = GameUI(screen, BASE_DIR / "assets")
    game: RacerGame | None = None

    state = STATE_MENU
    player_name = settings.get("last_player_name", "Player")
    last_run_summary: dict | None = None

    def apply_settings_now() -> None:
        save_settings(SETTINGS_PATH, settings)
        if game is not None:
            game.apply_settings(settings)
        ui.apply_settings(settings)

    apply_settings_now()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)  # защита от больших скачков при переключении окон

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            if state == STATE_MENU:
                action = ui.handle_menu_event(event)
                if action == "PLAY":
                    state = STATE_NAME_INPUT
                elif action == "LEADERBOARD":
                    leaderboard = load_leaderboard(LEADERBOARD_PATH)
                    state = STATE_LEADERBOARD
                elif action == "SETTINGS":
                    state = STATE_SETTINGS
                elif action == "QUIT":
                    running = False

            elif state == STATE_NAME_INPUT:
                action, updated_name = ui.handle_name_input_event(event, player_name)
                player_name = updated_name
                if action == "START":
                    clean_name = player_name.strip() or "Player"
                    player_name = clean_name
                    settings["last_player_name"] = clean_name
                    save_settings(SETTINGS_PATH, settings)

                    game = RacerGame(
                        width=WINDOW_WIDTH,
                        height=WINDOW_HEIGHT,
                        player_name=clean_name,
                        settings=settings,
                        assets_dir=BASE_DIR / "assets",
                    )
                    last_run_summary = None
                    state = STATE_PLAYING
                elif action == "BACK":
                    state = STATE_MENU

            elif state == STATE_PLAYING:
                if game is not None:
                    game.handle_event(event)

            elif state == STATE_GAME_OVER:
                action = ui.handle_game_over_event(event)
                if action == "RETRY":
                    game = RacerGame(
                        width=WINDOW_WIDTH,
                        height=WINDOW_HEIGHT,
                        player_name=player_name,
                        settings=settings,
                        assets_dir=BASE_DIR / "assets",
                    )
                    last_run_summary = None
                    state = STATE_PLAYING
                elif action == "MAIN_MENU":
                    game = None
                    state = STATE_MENU

            elif state == STATE_LEADERBOARD:
                action = ui.handle_leaderboard_event(event)
                if action == "BACK":
                    state = STATE_MENU

            elif state == STATE_SETTINGS:
                action, new_settings = ui.handle_settings_event(event, settings)
                if new_settings is not None:
                    settings = new_settings
                    apply_settings_now()
                if action == "BACK":
                    save_settings(SETTINGS_PATH, settings)
                    state = STATE_MENU

        # Обновление состояния игры
        if state == STATE_PLAYING and game is not None:
            game.update(dt)
            if game.is_finished:
                last_run_summary = game.get_summary()
                leaderboard = save_leaderboard(
                    LEADERBOARD_PATH,
                    entry={
                        "name": last_run_summary["name"],
                        "score": last_run_summary["score"],
                        "distance": last_run_summary["distance"],
                        "coins": last_run_summary["coins"],
                    },
                    top_n=10,
                )
                state = STATE_GAME_OVER

        # Отрисовка текущего экрана
        if state == STATE_MENU:
            ui.draw_main_menu()
        elif state == STATE_NAME_INPUT:
            ui.draw_name_input(player_name)
        elif state == STATE_PLAYING and game is not None:
            game.draw(screen)
        elif state == STATE_GAME_OVER:
            ui.draw_game_over(last_run_summary or {})
        elif state == STATE_LEADERBOARD:
            ui.draw_leaderboard(leaderboard)
        elif state == STATE_SETTINGS:
            ui.draw_settings(settings)

        pygame.display.flip()

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()