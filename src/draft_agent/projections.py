"""Multi-source projection collection with isolated source failures.

Sources intentionally return normalized observations. Site-specific parsers can be
added without changing the draft engine or cache contract.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from collections.abc import Callable, Mapping
from html import unescape
import json
import re
from urllib.request import Request, urlopen

from .models import Player


@dataclass(frozen=True)
class ProjectionObservation:
    source: str
    name: str
    position: str
    team: str
    projected_points: float | None = None
    rank: float | None = None


@dataclass(frozen=True)
class SourceResult:
    source: str
    url: str
    fetched_at: str
    observations: tuple[ProjectionObservation, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class ProjectionSource:
    name: str
    url: str
    parser: Callable[[str, str], list[ProjectionObservation]]


def scrape_sources(sources: list[ProjectionSource] | None = None, timeout: float = 10) -> list[SourceResult]:
    """Fetch all configured sources concurrently; one failure never cancels others."""
    sources = sources or DEFAULT_SOURCES
    with ThreadPoolExecutor(max_workers=min(10, len(sources))) as executor:
        futures = {executor.submit(_scrape_one, source, timeout): source for source in sources}
        return [future.result() for future in as_completed(futures)]


def merge_source_results(results: list[SourceResult], sleeper_players: Mapping[str, Mapping[str, object]]) -> list[Player]:
    """Join parsed source observations to Sleeper IDs and combine source evidence."""
    from .rankings import _name_keys, _normalize

    by_name_team: dict[tuple[str, str], list[tuple[str, Mapping[str, object]]]] = {}
    by_name: dict[str, list[tuple[str, Mapping[str, object]]]] = {}
    for sleeper_id, data in sleeper_players.items():
        team = _normalize(str(data.get("team", "")))
        for name in _name_keys(str(data.get("full_name", ""))):
            by_name_team.setdefault((name, team), []).append((str(sleeper_id), data))
            by_name.setdefault(name, []).append((str(sleeper_id), data))

    merged: dict[str, dict[str, object]] = {}
    for result in results:
        for observation in result.observations:
            candidates = []
            for name in _name_keys(observation.name):
                candidates = by_name_team.get((name, _normalize(observation.team)), []) or by_name.get(name, [])
                if candidates:
                    break
            if len(candidates) != 1:
                continue
            sleeper_id, data = candidates[0]
            record = merged.setdefault(sleeper_id, {
                "name": str(data.get("full_name") or observation.name),
                "position": str(data.get("position") or observation.position),
                "team": str(data.get("team") or observation.team),
                "ranks": {},
                "points": [],
            })
            ranks = record["ranks"]
            if observation.rank is not None:
                ranks[result.source] = observation.rank
            if observation.projected_points is not None:
                record["points"].append(observation.projected_points)

    players = []
    for sleeper_id, record in merged.items():
        points = record["points"]
        players.append(Player(
            player_id=sleeper_id,
            name=record["name"],
            position="DEF" if record["position"] == "DST" else record["position"],
            team=record["team"],
            projected_stats={"consensus_projected_points": sum(points) / len(points)} if points else {},
            external_rankings={source: 1 / max(rank, 1) for source, rank in record["ranks"].items()},
            availability="available" if sleeper_players[sleeper_id].get("active", True) else "inactive",
        ))
    return players


def _scrape_one(source: ProjectionSource, timeout: float) -> SourceResult:
    fetched_at = datetime.now(timezone.utc).isoformat()
    try:
        request = Request(source.url, headers={"User-Agent": "sleeper-draft-agent/0.1"})
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", "replace")
        observations = tuple(source.parser(body, source.name))
        return SourceResult(source.name, source.url, fetched_at, observations)
    except Exception as exc:
        return SourceResult(source.name, source.url, fetched_at, error=f"{type(exc).__name__}: {exc}")


def _unsupported_parser(_body: str, _source: str) -> list[ProjectionObservation]:
    """Placeholder until a source's published format is mapped and tested."""
    return []


def _item_list_parser(body: str, source: str) -> list[ProjectionObservation]:
    """Parse an ItemList JSON-LD ranking, as used by RotoBaller."""
    match = re.search(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', body, re.I | re.S)
    if not match:
        raise ValueError("ranking JSON-LD not found")
    payload = json.loads(unescape(match.group(1)))
    elements = payload.get("itemListElement", [])
    observations = []
    for element in elements:
        name = element.get("name", "")
        if not name:
            name = element.get("item", {}).get("name", "")
        if name:
            observations.append(ProjectionObservation(source, name, "", "", rank=float(element.get("position", 0))))
    return observations


def _draftsharks_parser(body: str, source: str) -> list[ProjectionObservation]:
    """Parse DraftSharks' free rankings ItemList JSON-LD."""
    match = re.search(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', body, re.I | re.S)
    if not match:
        raise ValueError("ranking JSON-LD not found")
    payloads = json.loads(unescape(match.group(1)))
    if isinstance(payloads, dict):
        payloads = payloads.get("@graph", [payloads])
    for payload in payloads:
        if payload.get("@type") == "ItemList" and payload.get("itemListElement"):
            return [ProjectionObservation(
                source,
                element.get("item", {}).get("name", ""),
                _position(element.get("item", {}).get("jobTitle", "")),
                element.get("item", {}).get("affiliation", {}).get("name", ""),
                rank=float(element.get("position", 0)),
            ) for element in payload["itemListElement"] if element.get("item", {}).get("name")]
    raise ValueError("DraftSharks ranking ItemList not found")


def _table_parser(body: str, source: str) -> list[ProjectionObservation]:
    """Parse the simple Rank/Name/Team/Position tables used by free ranking pages."""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.I | re.S)
    observations = []
    for row in rows:
        cells = [re.sub(r"<[^>]+>", "", cell).strip() for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.I | re.S)]
        cells = [re.sub(r"\s+", " ", unescape(cell)) for cell in cells]
        if len(cells) >= 4 and re.fullmatch(r"\d+\.", cells[0]) or len(cells) >= 4 and cells[0].isdigit():
            try:
                observations.append(ProjectionObservation(source, cells[1], cells[3], cells[2], rank=float(cells[0].rstrip("."))))
            except ValueError:
                continue
    if not observations:
        raise ValueError("ranking table rows not found")
    return observations


def _position(value: str) -> str:
    value = value.upper()
    match = re.search(r"\b(QB|RB|WR|TE|K|DEF|DST)\b", value)
    if match:
        return match.group(1)
    for phrase, position in (("QUARTERBACK", "QB"), ("RUNNING BACK", "RB"), ("WIDE RECEIVER", "WR"), ("TIGHT END", "TE")):
        if phrase in value:
            return position
    return ""


def _fantasypros_parser(body: str, source: str) -> list[ProjectionObservation]:
    from .rankings import _ECR_DATA
    import json

    match = _ECR_DATA.search(body)
    if not match:
        raise ValueError("consensus payload not found")
    rows = json.loads(match.group(1)).get("players", [])
    return [ProjectionObservation(
        source=source,
        name=row["player_name"],
        position="DEF" if row["player_position_id"] == "DST" else row["player_position_id"],
        team=row.get("player_team_id", ""),
        rank=float(row["rank_ecr"]),
    ) for row in rows]


# These URLs are source contracts, not a promise that every site permits scraping.
# Paywalls, robots policies, and markup changes are reported in SourceResult.error.
DEFAULT_SOURCES = [
    ProjectionSource("fantasypros", "https://www.fantasypros.com/nfl/rankings/consensus-cheatsheets.php", _fantasypros_parser),
    ProjectionSource("rotoballer", "https://www.rotoballer.com/nfl-fantasy-football-rankings-tiered-ppr/265860", _item_list_parser),
    ProjectionSource("draftsharks", "https://www.draftsharks.com/rankings/half-ppr", _draftsharks_parser),
    ProjectionSource("fantasy-football-calculator", "https://fantasyfootballcalculator.com/rankings/ppr", _table_parser),
    ProjectionSource("fantasy-six-pack", "https://fantasysixpack.net/fantasy-football-rankings/", _table_parser),
    ProjectionSource("nfl", "https://fantasy.nfl.com/research/projections", _unsupported_parser),
    ProjectionSource("yahoo", "https://sports.yahoo.com/fantasy/football/draft-rankings/", _unsupported_parser),
    ProjectionSource("sporting-news", "https://www.sportingnews.com/us/fantasy/news/fantasy-football-rankings/", _unsupported_parser),
    ProjectionSource("pff", "https://www.pff.com/news/fantasy-football-rankings", _unsupported_parser),
    ProjectionSource("rotowire", "https://www.rotowire.com/football/rankings.php", _unsupported_parser),
]
