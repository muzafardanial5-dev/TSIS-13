from __future__ import annotations

from pathlib import Path
from typing import Any
import pygame

from persistence import VALID_CAR_COLORS, VALID_DIFFICULTIES


class GameUI:
    """Нативные экраны Pygame без сторонних UI-библиотек для TSIS 3."""

    def __init__(self, screen: pygame.Surface, assets_dir: Path) -> None:
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.assets_dir = assets_dir
        self.sound_enabled = True

        self.font_title = pygame.font.SysFont("arial", 42, bold=True)
        self.font_heading = pygame.font.SysFont("arial", 28, bold=True)
        self.font_btn = pygame.font.SysFont("arial", 22, bold=True)
        self.font_text = pygame.font.SysFont("arial", 20)
        self.font_small = pygame.font.SysFont("arial", 16)

        self._button_rects: dict[str, pygame.Rect] = {}

    def apply_settings(self, settings: dict[str, Any]) -> None:
        self.sound_enabled = bool(settings.get("sound_enabled", True))

    def _draw_button(self, key: str, label: str, rect: pygame.Rect, active: bool = False) -> None:
        self._button_rects[key] = rect
        mouse_pos = pygame.mouse.get_pos()
        hovered = rect.collidepoint(mouse_pos)

        if active:
            fill = (37, 99, 235)
        elif hovered:
            fill = (51, 65, 85)
        else:
            fill = (30, 41, 59)

        border = (148, 163, 184) if hovered or active else (71, 85, 105)
        pygame.draw.rect(self.screen, fill, rect, border_radius=8)
        pygame.draw.rect(self.screen, border, rect, 2, border_radius=8)

        txt = self.font_btn.render(label, True, (248, 250, 252))
        self.screen.blit(txt, txt.get_rect(center=rect.center))

    def _clicked_button(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, rect in self._button_rects.items():
                if rect.collidepoint(event.pos):
                    return key
        return None

    # --- Main Menu ---
    def handle_menu_event(self, event: pygame.event.Event) -> str | None:
        clicked = self._clicked_button(event)
        if clicked in ("PLAY", "LEADERBOARD", "SETTINGS", "QUIT"):
            return clicked
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                return "PLAY"
            if event.key == pygame.K_ESCAPE:
                return "QUIT"
        return None

    def draw_main_menu(self) -> None:
        self.screen.fill((15, 23, 42))
        self._button_rects.clear()

        title = self.font_title.render("ARCADE RACER — TSIS 3", True, (248, 250, 252))
        self.screen.blit(title, title.get_rect(center=(self.width // 2, 110)))

        cx = self.width // 2 - 130
        bw, bh, gap = 260, 52, 18
        start_y = 210

        options = [
            ("PLAY", "Play"),
            ("LEADERBOARD", "Leaderboard"),
            ("SETTINGS", "Settings"),
            ("QUIT", "Quit"),
        ]
        for idx, (key, label) in enumerate(options):
            r = pygame.Rect(cx, start_y + idx * (bh + gap), bw, bh)
            self._draw_button(key, label, r)

    # --- Username Entry ---
    def handle_name_input_event(self, event: pygame.event.Event, current_name: str) -> tuple[str | None, str]:
        clicked = self._clicked_button(event)
        if clicked in ("START", "BACK"):
            return clicked, current_name

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                return "START", current_name
            if event.key == pygame.K_ESCAPE:
                return "BACK", current_name
            if event.key == pygame.K_BACKSPACE:
                return None, current_name[:-1]
            if event.unicode and event.unicode.isprintable() and len(current_name) < 20:
                return None, current_name + event.unicode

        return None, current_name

    def draw_name_input(self, current_name: str) -> None:
        self.screen.fill((15, 23, 42))
        self._button_rects.clear()

        heading = self.font_heading.render("Enter Driver Name", True, (248, 250, 252))
        self.screen.blit(heading, heading.get_rect(center=(self.width // 2, 160)))

        box = pygame.Rect(self.width // 2 - 180, 230, 360, 54)
        pygame.draw.rect(self.screen, (30, 41, 59), box, border_radius=8)
        pygame.draw.rect(self.screen, (96, 165, 250), box, 2, border_radius=8)

        shown = current_name if current_name else "_"
        name_surf = self.font_btn.render(shown, True, (248, 250, 252))
        self.screen.blit(name_surf, name_surf.get_rect(center=box.center))

        hint = self.font_small.render("Use A/D or Left/Right arrows to steer", True, (148, 163, 184))
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, 315)))

        self._draw_button("START", "Start Race", pygame.Rect(self.width // 2 - 130, 370, 260, 48), active=True)
        self._draw_button("BACK", "Back", pygame.Rect(self.width // 2 - 130, 434, 260, 44))

    # --- Settings ---
    def handle_settings_event(
        self,
        event: pygame.event.Event,
        settings: dict[str, Any],
    ) -> tuple[str | None, dict[str, Any] | None]:
        updated = dict(settings)
        changed = False

        clicked = self._clicked_button(event)
        if clicked == "BACK":
            return "BACK", updated if changed else None
        if clicked == "TOGGLE_SOUND":
            updated["sound_enabled"] = not bool(updated.get("sound_enabled", True))
            return None, updated
        if clicked and clicked.startswith("COLOR_"):
            col = clicked.removeprefix("COLOR_")
            if col in VALID_CAR_COLORS:
                updated["car_color"] = col
                return None, updated
        if clicked and clicked.startswith("DIFF_"):
            diff = clicked.removeprefix("DIFF_")
            if diff in VALID_DIFFICULTIES:
                updated["difficulty"] = diff
                return None, updated

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "BACK", None

        return None, None

    def draw_settings(self, settings: dict[str, Any]) -> None:
        self.screen.fill((15, 23, 42))
        self._button_rects.clear()

        heading = self.font_heading.render("Settings", True, (248, 250, 252))
        self.screen.blit(heading, heading.get_rect(center=(self.width // 2, 75)))

        sound_on = bool(settings.get("sound_enabled", True))
        self._draw_button(
            "TOGGLE_SOUND",
            f"Sound: {'ON' if sound_on else 'OFF'}",
            pygame.Rect(self.width // 2 - 140, 135, 280, 46),
            active=sound_on,
        )

        # Цвет машины
        col_lbl = self.font_text.render("Car Color:", True, (203, 213, 225))
        self.screen.blit(col_lbl, (self.width // 2 - 220, 210))
        cur_color = settings.get("car_color", "red")
        col_w = 82
        col_gap = 10
        total_col_w = len(VALID_CAR_COLORS) * col_w + (len(VALID_CAR_COLORS) - 1) * col_gap
        start_col_x = self.width // 2 - total_col_w // 2
        for idx, c in enumerate(VALID_CAR_COLORS):
            r = pygame.Rect(start_col_x + idx * (col_w + col_gap), 245, col_w, 40)
            self._draw_button(f"COLOR_{c}", c.capitalize(), r, active=(c == cur_color))

        # Сложность
        diff_lbl = self.font_text.render("Difficulty:", True, (203, 213, 225))
        self.screen.blit(diff_lbl, (self.width // 2 - 220, 320))
        cur_diff = settings.get("difficulty", "normal")
        diff_w = 130
        diff_gap = 14
        total_diff_w = len(VALID_DIFFICULTIES) * diff_w + (len(VALID_DIFFICULTIES) - 1) * diff_gap
        start_diff_x = self.width // 2 - total_diff_w // 2
        for idx, d in enumerate(VALID_DIFFICULTIES):
            r = pygame.Rect(start_diff_x + idx * (diff_w + diff_gap), 355, diff_w, 42)
            self._draw_button(f"DIFF_{d}", d.capitalize(), r, active=(d == cur_diff))

        self._draw_button("BACK", "Back", pygame.Rect(self.width // 2 - 120, 520, 240, 48))

    # --- Game Over ---
    def handle_game_over_event(self, event: pygame.event.Event) -> str | None:
        clicked = self._clicked_button(event)
        if clicked in ("RETRY", "MAIN_MENU"):
            return clicked
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                return "RETRY"
            if event.key == pygame.K_ESCAPE:
                return "MAIN_MENU"
        return None

    def draw_game_over(self, summary: dict[str, Any]) -> None:
        self.screen.fill((15, 23, 42))
        self._button_rects.clear()

        title = self.font_title.render("GAME OVER", True, (248, 113, 113))
        self.screen.blit(title, title.get_rect(center=(self.width // 2, 120)))

        lines = [
            f"Driver: {summary.get('name', 'Player')}",
            f"Score: {summary.get('score', 0)}",
            f"Distance: {summary.get('distance', 0.0)} m",
            f"Coins: {summary.get('coins', 0)}",
        ]
        for idx, text in enumerate(lines):
            surf = self.font_heading.render(text, True, (248, 250, 252))
            self.screen.blit(surf, surf.get_rect(center=(self.width // 2, 210 + idx * 44)))

        self._draw_button("RETRY", "Retry", pygame.Rect(self.width // 2 - 130, 420, 260, 50), active=True)
        self._draw_button("MAIN_MENU", "Main Menu", pygame.Rect(self.width // 2 - 130, 485, 260, 48))

    # --- Leaderboard ---
    def handle_leaderboard_event(self, event: pygame.event.Event) -> str | None:
        if self._clicked_button(event) == "BACK":
            return "BACK"
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
            return "BACK"
        return None

    def draw_leaderboard(self, entries: list[dict[str, Any]]) -> None:
        self.screen.fill((15, 23, 42))
        self._button_rects.clear()

        title = self.font_heading.render("Top 10 Leaderboard", True, (248, 250, 252))
        self.screen.blit(title, title.get_rect(center=(self.width // 2, 65)))

        header = self.font_text.render("Rank   Name                 Score       Distance", True, (148, 163, 184))
        self.screen.blit(header, (self.width // 2 - 250, 120))

        if not entries:
            empty = self.font_text.render("No records yet. Complete a race!", True, (203, 213, 225))
            self.screen.blit(empty, empty.get_rect(center=(self.width // 2, 250)))
        else:
            for idx, item in enumerate(entries[:10], start=1):
                line = (
                    f"#{idx:<3}  {str(item.get('name', 'Player')):<18} "
                    f"{int(item.get('score', 0)):<10} {float(item.get('distance', 0.0)):.1f} m"
                )
                row_surf = self.font_text.render(line, True, (248, 250, 252))
                self.screen.blit(row_surf, (self.width // 2 - 250, 155 + (idx - 1) * 34))

        self._draw_button("BACK", "Back", pygame.Rect(self.width // 2 - 120, 540, 240, 48))