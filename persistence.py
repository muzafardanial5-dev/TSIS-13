from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_SETTINGS: dict[str, Any] = {
    "sound_enabled": True,
    "car_color": "red",
    "difficulty": "normal",
    "last_player_name": "Player",
}

VALID_CAR_COLORS = ("red", "blue", "green", "yellow", "white")
VALID_DIFFICULTIES = ("easy", "normal", "hard")


def _normalize_settings(raw: Any) -> dict[str, Any]:
    merged = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        if isinstance(raw.get("sound_enabled"), bool):
            merged["sound_enabled"] = raw["sound_enabled"]
        if raw.get("car_color") in VALID_CAR_COLORS:
            merged["car_color"] = raw["car_color"]
        if raw.get("difficulty") in VALID_DIFFICULTIES:
            merged["difficulty"] = raw["difficulty"]
        name = raw.get("last_player_name")
        if isinstance(name, str) and name.strip():
            merged["last_player_name"] = name.strip()[:20]
    return merged


def load_settings(path: Path) -> dict[str, Any]:
    if not path.exists():
        settings = dict(DEFAULT_SETTINGS)
        save_settings(path, settings)
        return settings
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        normalized = _normalize_settings(data)
        return normalized
    except (OSError, json.JSONDecodeError):
        return dict(DEFAULT_SETTINGS)


def save_settings(path: Path, settings: dict[str, Any]) -> None:
    normalized = _normalize_settings(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")


def _normalize_entry(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    name = raw.get("name")
    score = raw.get("score")
    distance = raw.get("distance")
    coins = raw.get("coins", 0)
    if not isinstance(name, str) or not name.strip():
        return None
    if not isinstance(score, (int, float)) or not isinstance(distance, (int, float)):
        return None
    return {
        "name": name.strip()[:20],
        "score": int(round(score)),
        "distance": round(float(distance), 1),
        "coins": int(coins) if isinstance(coins, (int, float)) else 0,
    }


def load_leaderboard(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[]\n", encoding="utf-8")
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return []
        entries = [item for raw in data if (item := _normalize_entry(raw)) is not None]
        entries.sort(key=lambda x: (-x["score"], -x["distance"]))
        return entries[:10]
    except (OSError, json.JSONDecodeError):
        return []


def save_leaderboard(
    path: Path,
    entry: dict[str, Any],
    top_n: int = 10,
) -> list[dict[str, Any]]:
    entries = load_leaderboard(path)
    normalized = _normalize_entry(entry)
    if normalized is not None:
        entries.append(normalized)
    entries.sort(key=lambda x: (-x["score"], -x["distance"]))
    top_entries = entries[:top_n]

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(top_entries, ensure_ascii=False, indent=2), encoding="utf-8")
    return top_entries