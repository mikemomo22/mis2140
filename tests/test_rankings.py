import pytest

from draft_agent.rankings import join_to_sleeper_ids, scrape_top_players


def test_scrape_top_players_parses_consensus_payload():
    html = '''<script>var ecrData = {"players": [
      {"player_id": 42, "player_name": "Test Runner", "player_team_id": "TST",
       "player_position_id": "RB", "rank_ecr": 3, "rank_ave": "3.2"}
    ]};</script>'''
    players = scrape_top_players(1, get_html=lambda: html)
    assert players[0].name == "Test Runner"
    assert players[0].player_id == "fantasypros:42"
    assert players[0].external_rankings["fantasypros_consensus"] == 1 / 3


def test_join_to_sleeper_ids_prefers_name_and_team():
    rankings = scrape_top_players(1, get_html=lambda: '''<script>var ecrData = {"players": [
      {"player_id": 42, "player_name": "Ja'Marr Chase", "player_team_id": "CIN",
       "player_position_id": "WR", "rank_ecr": 1}
    ]};</script>''')
    joined = join_to_sleeper_ids(rankings, {
      "wrong": {"full_name": "Ja'Marr Chase", "team": "CLE", "position": "WR"},
      "7564": {"full_name": "Ja'Marr Chase", "team": "CIN", "position": "WR", "active": True},
    })
    assert joined[0].player_id == "7564"


def test_join_rejects_ambiguous_name_only_match():
    ranking = scrape_top_players(1, get_html=lambda: '''<script>var ecrData = {"players": [
      {"player_id": 42, "player_name": "Test Runner", "player_team_id": "",
       "player_position_id": "RB", "rank_ecr": 1}
    ]};</script>''')
    with pytest.raises(ValueError, match="Could not uniquely map"):
      join_to_sleeper_ids(ranking, {
        "1": {"full_name": "Test Runner", "team": "AAA", "position": "RB"},
        "2": {"full_name": "Test Runner", "team": "BBB", "position": "RB"},
      })