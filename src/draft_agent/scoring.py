from collections.abc import Mapping


DEFAULT_SCORING: dict[str, float] = {
    "pass_yd": 0.04, "pass_td": 4, "pass_2pt": 2, "pass_int": -1,
    "rush_yd": 0.1, "rush_td": 6, "rush_2pt": 2,
    "reception": 1, "rec_yd": 0.1, "rec_td": 6, "rec_2pt": 2,
    "fg_0_19": 3, "fg_20_29": 3, "fg_30_39": 3, "fg_40_49": 4,
    "fg_50_59": 5, "fg_60_plus": 6, "pat_made": 1, "fg_missed": -1, "pat_missed": -1,
    "def_td": 6, "points_allowed_0": 10, "points_allowed_1_6": 7,
    "points_allowed_7_13": 4, "points_allowed_14_20": 1,
    "points_allowed_28_34": -1, "points_allowed_35_plus": -4,
    "sack": 1, "def_int": 2, "fumble_recovery": 2, "safety": 2,
    "forced_fumble": 1, "blocked_kick": 2, "st_td": 6, "st_forced_fumble": 1,
    "st_fumble_recovery": 1, "fumble_lost": -2, "fumble_recovery_td": 6,
}


def fantasy_points(stats: Mapping[str, float], scoring: Mapping[str, float] = DEFAULT_SCORING) -> float:
    """Calculate points from normalized stat keys; unknown stats are ignored."""
    return sum(float(stats.get(stat, 0)) * value for stat, value in scoring.items())
