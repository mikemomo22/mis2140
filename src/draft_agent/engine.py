from collections import defaultdict
from collections.abc import Iterable, Mapping

from .models import DraftState, Player, Recommendation, RosterRequirements
from .scoring import DEFAULT_SCORING, fantasy_points


class DraftEngine:
    def __init__(self, players: Iterable[Player], requirements: RosterRequirements | None = None,
                 scoring: Mapping[str, float] = DEFAULT_SCORING):
        self.players = list(players)
        self.requirements = requirements or RosterRequirements()
        self.scoring = scoring

    def recommend(self, state: DraftState, position: str | None = None, limit: int = 10) -> list[Recommendation]:
        available = [p for p in self.players if p.player_id not in state.drafted_player_ids and p.availability == "available"]
        if position:
            position = position.upper()
            available = [p for p in available if self._eligible_for_slot(p, position)]
        points_by_position: dict[str, list[float]] = defaultdict(list)
        for player in available:
            points_by_position[player.position].append(self._points(player))
        replacement = {
            position: self._replacement_value(values, position)
            for position, values in points_by_position.items()
        }
        recommendations = []
        for player in available:
            points = self._points(player)
            vorp = points - replacement.get(player.position, 0.0)
            ranking_bonus = sum(player.external_rankings.values()) / max(len(player.external_rankings), 1)
            score = points + vorp + ranking_bonus - player.news_penalty
            recommendations.append(Recommendation(
                player, score, points, vorp,
                f"{points:.1f} projected points, {vorp:.1f} VORP, {len(player.external_rankings)} ranking feeds",
            ))
        return sorted(recommendations, key=lambda item: item.score, reverse=True)[:limit]

    def _points(self, player: Player) -> float:
        return fantasy_points(player.projected_stats, self.scoring)

    def _replacement_value(self, values: list[float], position: str) -> float:
        starter_count = self.requirements.starters.get(position, 0)
        flex_count = self.requirements.starters.get("FLEX", 0) + self.requirements.starters.get("SUPER_FLEX", 0)
        slot_count = starter_count + (flex_count if position in {"QB", "RB", "WR", "TE"} else 0)
        if not values or slot_count == 0:
            return 0.0
        return sorted(values, reverse=True)[min(slot_count, len(values)) - 1]

    @staticmethod
    def _eligible_for_slot(player: Player, slot: str) -> bool:
        return player.position == slot or (slot in {"FLEX", "SUPER_FLEX"} and player.position in {"QB", "RB", "WR", "TE"})
