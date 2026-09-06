# Sleeper Draft Agent

This repository contains the foundation for a live, cache-first fantasy football draft assistant. It calculates league-specific projected points, positional replacement value, ranking-feed consensus, and news penalties before a pick starts. The pick decision reads only from an in-memory snapshot, so external analysis is not performed inside the 120-second timer.

## Current league configuration

The supplied draft endpoint reports a 14-team, 19-round snake draft with a 120-second timer, 7 bench slots, 2 flex slots, and 1 super-flex slot. Your confirmed super-flex accepts QB, RB, WR, or TE. The code uses those values as defaults but keeps roster requirements configurable.

## Run

```bash
PYTHONPATH=src python -m draft_agent.cli --league-id 1389704443460603904
# Manual recommendation list, overall
PYTHONPATH=src python -m draft_agent.cli --recommend --limit 10
# Manual recommendation list for a position or flex slot
PYTHONPATH=src python -m draft_agent.cli --recommend --position RB --limit 5
# Current public consensus ranking snapshot (top 10)
PYTHONPATH=src python -m draft_agent.cli --scrape-top10
```

The package is under `src/`. Add adapters that produce `Player` objects with normalized projected stat keys such as `pass_yd`, `rush_yd`, `reception`, `rec_yd`, `rec_td`, `fumble_lost`, and the defensive/kicking keys in `draft_agent.scoring.DEFAULT_SCORING`. Multiple ranking sources belong in `external_rankings`; the engine averages them and subtracts `news_penalty`.

`draft_agent.rankings` currently reads the server-rendered FantasyPros consensus payload and joins it to Sleeper's `/v1/players/nfl` catalog. Its rank is stored as ranking evidence only; it is not treated as a projected fantasy-point total. The join fails closed when a name is missing or ambiguous.

The 10-source registry is available with:

```bash
PYTHONPATH=src python -m draft_agent.cli --scrape-10-sources
```

Each site is fetched independently and reports either normalized observations or an error. Tested free parsers currently cover FantasyPros, RotoBaller, DraftSharks, Fantasy Football Calculator, and Fantasy Six Pack. The remaining sources are registered endpoints awaiting site-specific parsers or licensed APIs. This is deliberate: paywalls, robots rules, and markup changes must not be bypassed, and a ranking page must not be misrepresented as a projected point total.

To merge whatever projection rows were successfully parsed into Sleeper player IDs:

```bash
PYTHONPATH=src python -m draft_agent.cli --merge-projections --limit 10
```

The merge averages `projected_points` only when a source actually supplies that field. Source ranks become ranking evidence. It does not convert a rank into fantasy points.

## Important integration boundary

`SleeperClient` reads draft metadata and picks. Sleeper's documented API does not provide a public draft-pick submission endpoint, so this project does not fake one. A future `PickExecutor` should be added only after confirming an approved write or UI automation path, with a human confirmation, retry/idempotency handling, and a fail-closed behavior when the cache is stale.

The recommendation workflow is manual-only: it reads the current drafted-player list, prints available suggestions, and never submits a pick. You make the selection yourself in the Sleeper app.

## Production checklist

- Load Sleeper players, league scoring, draft picks, and roster state into the cache before the draft.
- Add at least two independent projection/ranking feeds, timestamps, source weights, and outlier handling.
- Add injury/news providers with source trust, recency decay, and a review queue instead of keyword-only penalties.
- Model bye weeks, depth charts, team games, schedule strength, positional eligibility, and keeper/roster rules.
- Add a draft-room clock, stale-data alarm, audit log, dry-run mode, and a human override.
- Test projection math against hand-calculated examples and replay historical draft states before going live.
