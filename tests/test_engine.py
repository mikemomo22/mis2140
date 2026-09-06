from draft_agent.engine import DraftEngine
from draft_agent.models import DraftState, Player, RosterRequirements
from draft_agent.scoring import fantasy_points


def test_scoring_matches_league_rules():
    assert fantasy_points({"pass_yd": 25, "pass_td": 1, "pass_int": 1}) == 4
    assert fantasy_points({"reception": 5, "rec_yd": 80, "rec_td": 1, "fumble_lost": 1}) == 17


def test_recommendation_excludes_drafted_players_and_filters_position():
    players = [
        Player("qb", "Quarterback", "QB", projected_stats={"pass_yd": 3000, "pass_td": 25}),
        Player("rb", "Running Back", "RB", projected_stats={"rush_yd": 1200, "rush_td": 10}),
    ]
    engine = DraftEngine(players)
    recommendations = engine.recommend(DraftState({"qb"}), position="RB")
    assert [item.player.player_id for item in recommendations] == ["rb"]


def test_super_flex_accepts_quarterbacks():
    quarterback = Player("qb", "Quarterback", "QB", projected_stats={"pass_td": 1})
    assert DraftEngine([quarterback])._eligible_for_slot(quarterback, "SUPER_FLEX")


def test_vorp_uses_flex_slots_for_skill_positions():
    players = [
        Player(str(index), f"WR {index}", "WR", projected_stats={"rec_yd": yards})
        for index, yards in enumerate((1000, 900, 800, 700, 600, 500, 400), start=1)
    ]
    requirements = RosterRequirements(starters={"WR": 3, "FLEX": 2}, bench=0)
    recommendations = DraftEngine(players, requirements).recommend(DraftState())
    assert recommendations[0].player.name == "WR 1"
    assert recommendations[0].vorp == 40
    assert recommendations[-1].vorp == -20