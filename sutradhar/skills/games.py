"""Find and launch games from Steam, Epic, your own list and the Start menu -- by name, in any script."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from ..i18n.match import similarity
from ..platform_win import win
from .apps import find_installed
from .base import Ctx, fail, ok, skill

_cache: tuple[float, list] = (0.0, [])


def steam_root() -> Path | None:
    if win.IS_WIN:
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
            p = Path(winreg.QueryValueEx(k, "SteamPath")[0])
            if p.exists():
                return p
        except Exception:
            pass
        for cand in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"):
            if Path(cand).exists():
                return Path(cand)
    return None


def parse_steam_library(root: Path) -> list[tuple[str, str]]:
    """[(game name, steam://rungameid/<id>)] from libraryfolders.vdf and every appmanifest_*.acf."""
    libs = [root / "steamapps"]
    vdf = root / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="ignore")):
            libs.append(Path(m.group(1).replace("\\\\", "\\")) / "steamapps")
    games, seen = [], set()
    for lib in libs:
        for acf in lib.glob("appmanifest_*.acf"):
            txt = acf.read_text(encoding="utf-8", errors="ignore")
            aid, name = re.search(r'"appid"\s+"(\d+)"', txt), re.search(r'"name"\s+"([^"]+)"', txt)
            if aid and name and aid.group(1) not in seen and "Steamworks" not in name.group(1) and "Redistributable" not in name.group(1):
                seen.add(aid.group(1))
                games.append((name.group(1), f"steam://rungameid/{aid.group(1)}"))
    return games


def parse_epic(manifest_dir: Path) -> list[tuple[str, str]]:
    out = []
    for f in manifest_dir.glob("*.item"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("bIsApplication", True) and d.get("DisplayName"):
                uri = (f"com.epicgames.launcher://apps/{d['CatalogNamespace']}%3A{d['CatalogItemId']}%3A{d['AppName']}"
                       "?action=launch&silent=true")
                out.append((d["DisplayName"], uri))
        except Exception:
            continue
    return out


def library(settings, max_age: float = 300) -> list[tuple[str, str]]:
    global _cache
    if time.time() - _cache[0] < max_age and _cache[1]:
        return _cache[1]
    games: list[tuple[str, str]] = []
    r = steam_root()
    if r:
        games += parse_steam_library(r)
    epic = Path(os.environ.get("PROGRAMDATA", "C:\\ProgramData")) / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    if epic.exists():
        games += parse_epic(epic)
    games += [(n, p) for n, p in (settings["games"] or {}).items()]
    games.sort(key=lambda g: g[0].casefold())
    _cache = (time.time(), games)
    return games


def match_games(query: str, games: list[tuple[str, str]], limit: int = 4) -> list[tuple[str, str, float]]:
    scored = [(name, target, similarity(query, name)) for name, target in games]
    scored.sort(key=lambda x: -x[2])
    return [s for s in scored[:limit] if s[2] >= 80]


@skill("game.launch")
def game_launch(ctx: Ctx, game: str, **_):
    hits = match_games(game, library(ctx.settings))
    if len(hits) > 1 and hits[0][2] - hits[1][2] < 6 and hits[0][2] < 100:
        def pick(target):
            name = next(n for n, t, _ in hits if t == target)
            return _launch(ctx, name, target)
        return ctx.ask("q.game_many", [(n, t) for n, t, _ in hits], pick, "choice")
    if hits:
        return _launch(ctx, hits[0][0], hits[0][1])
    other = find_installed(game, 1)                       # Store / launcher games that only live in the Start menu
    if other:
        return _launch(ctx, other[0][0], other[0][1])
    return fail("r.game_missing", name=game)


def _launch(ctx: Ctx, name: str, target: str):
    if target.startswith(("steam://", "com.epicgames")):
        import webbrowser
        webbrowser.open(target)
        done = True
    else:
        done = win.launch(target)
    return ok("r.game_launched", name=name) if done else fail("r.game_missing", name=name)


@skill("game.list")
def game_list(ctx: Ctx, **_):
    games = library(ctx.settings)
    if not games:
        return ok("r.games_none", answer=True)
    return ok("r.games_list", answer=True, names=", ".join(n for n, _ in games[:12]))
