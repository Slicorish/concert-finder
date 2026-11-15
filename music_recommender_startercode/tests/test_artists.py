"""
Tests for Phase 2 artist ranking (src/artists.py).

Small hand-built catalogs pin down the behavior of each ranking rule; the last
tests run every profile in src/main.py against the real data/songs.csv.
"""

import pytest

from src.artists import RANKING_RULES, group_by_artist, recommend_artists
from src.main import PROFILES
from src.recommender import load_songs

PREFS = {"genre": "pop", "energy": 0.8}


def _song(i, artist, genre="pop", energy=0.8):
    return {"id": i, "title": f"Song {i}", "artist": artist, "genre": genre,
            "mood": "happy", "energy": energy}


# "Hit" has one perfect song and two poor ones; "Steady" has three good songs;
# the fillers exist only so k=3 has enough artists to choose from.
CATALOG = [
    _song(1, "Hit"),                                 # 1.00
    _song(2, "Hit", genre="metal", energy=0.1),      # low
    _song(3, "Hit", genre="metal", energy=0.2),      # low
    _song(4, "Steady", energy=0.7),                  # 0.95
    _song(5, "Steady", energy=0.7),
    _song(6, "Steady", energy=0.7),
    _song(7, "Filler A", genre="jazz", energy=0.5),
    _song(8, "Filler B", genre="jazz", energy=0.4),
]


def test_group_by_artist_sorts_each_artist_best_first():
    groups = group_by_artist([(0.2, _song(1, "A")), (0.9, _song(2, "A")), (0.5, _song(3, "B"))])
    assert [s for s, _ in groups["A"]] == [0.9, 0.2]
    assert len(groups["B"]) == 1


def test_best_rule_rewards_a_single_great_song():
    picks = recommend_artists(PREFS, CATALOG, k=3, rule="best")
    assert picks[0].artist == "Hit"
    assert picks[0].score == pytest.approx(1.0)


def test_mean_rule_rewards_consistency():
    picks = recommend_artists(PREFS, CATALOG, k=3, rule="mean")
    assert picks[0].artist == "Steady"


def test_shown_songs_are_limited_and_explained():
    pick = recommend_artists(PREFS, CATALOG, k=3, songs_per_artist=2)[0]
    assert pick.song_count == 3
    assert len(pick.songs) == 2
    scores = [score for _, score, _ in pick.songs]
    assert scores == sorted(scores, reverse=True)
    assert all(isinstance(why, str) and why for _, _, why in pick.songs)


def test_ties_are_deterministic():
    tied = [_song(1, "beta"), _song(2, "Alpha"), _song(3, "gamma")]
    assert [p.artist for p in recommend_artists(PREFS, tied, k=3)] == ["Alpha", "beta", "gamma"]


@pytest.mark.parametrize("k", [2, 6])
def test_k_outside_3_to_5_is_rejected(k):
    with pytest.raises(ValueError):
        recommend_artists(PREFS, CATALOG, k=k)


def test_unknown_rule_is_rejected():
    with pytest.raises(ValueError):
        recommend_artists(PREFS, CATALOG, k=3, rule="median")


@pytest.fixture(scope="module")
def songs():
    return load_songs("data/songs.csv")


@pytest.mark.parametrize("name", PROFILES)
@pytest.mark.parametrize("rule", RANKING_RULES)
def test_every_profile_returns_five_distinct_artists(songs, name, rule):
    picks = recommend_artists(PROFILES[name], songs, k=5, rule=rule)
    assert len({p.artist for p in picks}) == 5
    assert [p.score for p in picks] == sorted((p.score for p in picks), reverse=True)


def test_profiles_are_diverse(songs):
    """Different profiles should not keep surfacing the same artists."""
    tops = {name: {p.artist for p in recommend_artists(prefs, songs)} for name, prefs in PROFILES.items()}
    names = list(tops)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert len(tops[a] & tops[b]) <= 1, f"{a} and {b} share too many artists"
