from draft_agent.projections import ProjectionObservation, SourceResult, merge_source_results


def test_merge_source_results_joins_and_averages_projection_points():
    results = [
        SourceResult("one", "one", "now", (ProjectionObservation("one", "Test Runner", "RB", "TST", 100, 2),)),
        SourceResult("two", "two", "now", (ProjectionObservation("two", "Test Runner", "RB", "TST", 120, 4),)),
    ]
    players = merge_source_results(results, {
        "123": {"full_name": "Test Runner", "team": "TST", "position": "RB", "active": True},
    })
    assert players[0].player_id == "123"
    assert players[0].projected_stats["consensus_projected_points"] == 110
    assert set(players[0].external_rankings) == {"one", "two"}