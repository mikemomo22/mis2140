import json
import re
from collections.abc import Callable
from typing import Mapping
from urllib.request import Request, urlopen

from .models import Player

FANTASYPROS_CONSENSUS_URL = "https://www.fantasypros.com/nfl/rankings/consensus-cheatsheets.php"
_ECR_DATA = re.compile(r"var ecrData = (\{.*?\});", re.DOTALL)


def scrape_top_players(limit: int = 10, get_html: Callable[[], str] | None = None) -> list[Player]:
    """Return consensus-ranked players as ranking evidence, not stat projections."""
    html = get_html() if get_html else _download(FANTASYPROS_CONSENSUS_URL)
    match = _ECR_DATA.search(html)
    if not match:
        raise ValueError("FantasyPros consensus ranking payload was not found")
    payload = json.loads(match.group(1))
    players = []
    for row in payload.get("players", [])[:limit]:
        rank = float(row["rank_ecr"])
        players.append(Player(
            player_id=f"fantasypros:{row['player_id']}",
            name=row["player_name"],
            position="DEF" if row["player_position_id"] == "DST" else row["player_position_id"],
            team=row.get("player_team_id", ""),
            external_rankings={"fantasypros_consensus": 1.0 / max(rank, 1.0)},
        ))
    return players


def join_to_sleeper_ids(rankings: list[Player], sleeper_players: Mapping[str, Mapping[str, object]]) -> list[Player]:
    """Replace source IDs with Sleeper IDs without accepting ambiguous matches."""
    by_name: dict[str, list[tuple[str, Mapping[str, object]]]] = {}
    by_name_team: dict[tuple[str, str], list[tuple[str, Mapping[str, object]]]] = {}
    for sleeper_id, data in sleeper_players.items():
        team = _normalize(str(data.get("team", "")))
        for name in _name_keys(str(data.get("full_name", ""))):
            by_name.setdefault(name, []).append((str(sleeper_id), data))
            by_name_team.setdefault((name, team), []).append((str(sleeper_id), data))

    joined = []
    for ranking in rankings:
        team = _normalize(ranking.team)
        candidates = []
        for name in _name_keys(ranking.name):
            candidates = by_name_team.get((name, team), []) or by_name.get(name, [])
            if candidates:
                break
        if len(candidates) != 1:
            raise ValueError(f"Could not uniquely map {ranking.name} ({ranking.team}) to Sleeper")
        sleeper_id, data = candidates[0]
        position = str(data.get("position") or ranking.position)
        joined.append(Player(
            player_id=sleeper_id,
            name=str(data.get("full_name") or ranking.name),
            position="DEF" if position == "DST" else position,
            team=str(data.get("team") or ranking.team),
            external_rankings=ranking.external_rankings,
            availability="available" if data.get("active", True) else "inactive",
        ))
    return joined


def _normalize(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _name_keys(value: str) -> tuple[str, ...]:
    normalized = _normalize(value)
    if not normalized:
        return ()
    without_suffix = re.sub(r"(jr|sr|ii|iii|iv)$", "", normalized)
    return (normalized,) if without_suffix == normalized else (normalized, without_suffix)


def _download(url: str) -> str:
    request = Request(url, headers={"User-Agent": "sleeper-draft-agent/0.1"})
    with urlopen(request, timeout=10) as response:
        return response.read().decode("utf-8", "replace")
