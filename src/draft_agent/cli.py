import argparse

from .engine import DraftEngine
from .models import DraftState
from .rankings import join_to_sleeper_ids, scrape_top_players
from .projections import merge_source_results, scrape_sources
from .sleeper import SleeperClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Recommend the best available fantasy football player.")
    parser.add_argument("--league-id", default="1389704443460603904")
    parser.add_argument("--position", help="Restrict to QB, RB, WR, TE, K, DEF, FLEX, or SUPER_FLEX")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--recommend", action="store_true", help="Show available players for manual selection")
    parser.add_argument("--scrape-top10", action="store_true", help="Print current FantasyPros consensus top players")
    parser.add_argument("--scrape-10-sources", action="store_true", help="Fetch the configured 10-source projection registry")
    parser.add_argument("--merge-projections", action="store_true", help="Fetch sources and merge parsed data to Sleeper IDs")
    args = parser.parse_args()
    if args.scrape_10_sources:
        for result in scrape_sources():
            state = f"{len(result.observations)} rows" if not result.error else f"ERROR: {result.error}"
            print(f"{result.source}: {state} ({result.fetched_at})")
        return
    if args.merge_projections:
        client = SleeperClient(args.league_id)
        results = scrape_sources()
        players = merge_source_results(results, client.players())
        print(f"Merged {len(players)} Sleeper players from {sum(bool(result.observations) for result in results)} parsed sources")
        for player in sorted(players, key=lambda item: sum(item.external_rankings.values()), reverse=True)[:args.limit]:
            print(f"{player.name} ({player.position}, {player.team}) Sleeper ID: {player.player_id} sources: {len(player.external_rankings)}")
        return
    if args.scrape_top10:
        client = SleeperClient(args.league_id)
        players = join_to_sleeper_ids(scrape_top_players(10), client.players())
        for rank, player in enumerate(players, start=1):
            print(f"{rank}. {player.name} ({player.position}, {player.team}) Sleeper ID: {player.player_id}")
        return
    client = SleeperClient(args.league_id)
    draft = client.drafts()[0]
    print(f"League: {draft['league_id']} | timer: {draft['settings']['pick_timer']} seconds | status: {draft['status']}")
    if not args.recommend:
        print("Use --recommend to display options for manual selection. This tool never submits picks.")
        return
    draft_id = draft["draft_id"]
    drafted_ids = {str(pick["player_id"]) for pick in client.picks(draft_id) if pick.get("player_id")}
    players = merge_source_results(scrape_sources(), client.players())
    engine = DraftEngine(players)
    recommendations = engine.recommend(DraftState(drafted_player_ids=drafted_ids), args.position, args.limit)
    print(f"Manual recommendations ({len(drafted_ids)} players already drafted):")
    for recommendation in recommendations:
        print(f"{recommendation.player.name}: {recommendation.score:.1f} ({recommendation.reason})")


if __name__ == "__main__":
    main()
