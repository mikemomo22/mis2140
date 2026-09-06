from dataclasses import dataclass, field
from typing import Mapping

POSITIONS = ("QB", "RB", "WR", "TE", "K", "DEF")


@dataclass(frozen=True)
class Player:
    player_id: str
    name: str
    position: str
    team: str = ""
    projected_stats: Mapping[str, float] = field(default_factory=dict)
    external_rankings: Mapping[str, float] = field(default_factory=dict)
    availability: str = "available"
    news_penalty: float = 0.0


@dataclass(frozen=True)
class RosterRequirements:
    """Default roster, including one super-flex slot for QB/RB/WR/TE."""
    starters: Mapping[str, int] = field(default_factory=lambda: {
        "QB": 1, "RB": 2, "WR": 3, "TE": 1, "FLEX": 2, "SUPER_FLEX": 1, "K": 1, "DEF": 1,
    })
    bench: int = 7

    @property
    def total_slots(self) -> int:
        return sum(self.starters.values()) + self.bench


@dataclass
class DraftState:
    drafted_player_ids: set[str] = field(default_factory=set)
    roster: list[Player] = field(default_factory=list)


@dataclass(frozen=True)
class Recommendation:
    player: Player
    score: float
    fantasy_points: float
    vorp: float
    reason: str
