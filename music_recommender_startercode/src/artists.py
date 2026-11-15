"""
Artist-level recommendations (Phase 2).

Songs are scored with the same rule as recommend_songs(), grouped by their
primary artist, and each artist is ranked by one number computed from their
songs' scores. The top few artists (3 to 5) are returned with their best songs
as evidence, which is what the SeatGeek lookup will later search for.

Ranking rules (see RANKING_RULES):
- "best": an artist's single highest song score.
- "mean": the average score across all of the artist's songs in the catalog.

DEFAULT_RULE is "best". The comparison that led to it is in the README
(Phase 2) and is reproducible with `python3 -m src.artists --compare`.
"""

from collections import defaultdict
from dataclasses import dataclass
from itertools import islice
from operator import itemgetter
from statistics import mean
from typing import Callable, Dict, Iterable, Iterator, List, Sequence, Tuple

from src.recommender import _active_weights, _score, explain_song

# Each rule turns an artist's song scores (sorted best first) into one number.
RANKING_RULES: Dict[str, Callable[[Sequence[float]], float]] = {
    "best": lambda scores: scores[0],
    "mean": mean,
}
DEFAULT_RULE = "best"
MIN_ARTISTS, MAX_ARTISTS = 3, 5


@dataclass
class ArtistPick:
    """One recommended artist: their ranking score and the songs behind it."""
    artist: str
    score: float
    song_count: int  # songs by this artist in the catalog, not just the ones shown
    songs: List[Tuple[Dict, float, str]]  # (song, score, explanation), best first


def group_by_artist(scored: Iterable[Tuple[float, Dict]]) -> Dict[str, List[Tuple[float, Dict]]]:
    """Groups (score, song) pairs by primary artist, best song first within each artist."""
    groups: Dict[str, List[Tuple[float, Dict]]] = defaultdict(list)
    for score, song in scored:
        groups[song["artist"]].append((score, song))
    for entries in groups.values():
        entries.sort(key=itemgetter(0), reverse=True)
    return dict(groups)


def rank_artists(
    user_prefs: Dict,
    songs: Iterable[Dict],
    songs_per_artist: int = 2,
    rule: str = DEFAULT_RULE,
) -> Iterator[ArtistPick]:
    """
    Yields every artist in the catalog for a profile, best first.

    Every song is scored, songs are grouped by primary artist, and each artist
    gets RANKING_RULES[rule] of their song scores. Ties are broken by the mean
    score, then by name, so the order is deterministic. Explanations are built
    lazily, only for the artists the caller actually takes, so the pipeline can
    keep walking down the list when an artist has no upcoming shows.
    """
    if rule not in RANKING_RULES:
        raise ValueError(f"Unknown rule '{rule}'. Choose from: {', '.join(RANKING_RULES)}")
    aggregate = RANKING_RULES[rule]

    weights = _active_weights(user_prefs)
    groups = group_by_artist((_score(user_prefs, weights, song), song) for song in songs)

    ranked = sorted(
        groups.items(),
        key=lambda item: (
            -aggregate([s for s, _ in item[1]]),
            -mean(s for s, _ in item[1]),
            item[0].casefold(),
        ),
    )

    for artist, entries in ranked:
        shown = [
            (song, score, "; ".join(explain_song(user_prefs, weights, song)) or "no strong matches")
            for score, song in entries[:songs_per_artist]
        ]
        yield ArtistPick(artist, aggregate([s for s, _ in entries]), len(entries), shown)


def recommend_artists(
    user_prefs: Dict,
    songs: Iterable[Dict],
    k: int = MAX_ARTISTS,
    songs_per_artist: int = 2,
    rule: str = DEFAULT_RULE,
) -> List[ArtistPick]:
    """Returns the top k artists (3 to 5) for a profile, best first. See rank_artists()."""
    if not MIN_ARTISTS <= k <= MAX_ARTISTS:
        raise ValueError(f"k must be between {MIN_ARTISTS} and {MAX_ARTISTS}, got {k}")
    return list(islice(rank_artists(user_prefs, songs, songs_per_artist, rule), k))


def compare_rules(user_prefs: Dict, songs: List[Dict], k: int = MAX_ARTISTS) -> Dict[str, List[ArtistPick]]:
    """Runs every ranking rule on the same profile so their picks can be compared."""
    return {rule: recommend_artists(user_prefs, songs, k=k, rule=rule) for rule in RANKING_RULES}


if __name__ == "__main__":
    # python3 -m src.artists --compare : prints best vs mean for every profile.
    from src.profiles import PROFILES
    from src.recommender import load_songs

    catalog = load_songs("data/songs.csv")
    for name, prefs in PROFILES.items():
        print(f"\n=== {name} ({prefs.get('genre', 'any genre')} / {prefs.get('mood', 'any mood')}) ===")
        results = compare_rules(prefs, catalog)
        for rule, picks in results.items():
            row = ", ".join(f"{p.artist} {p.score:.2f} (n={p.song_count})" for p in picks)
            print(f"  {rule:>4}: {row}")
        overlap = {p.artist for p in results["best"]} & {p.artist for p in results["mean"]}
        print(f"  overlap: {len(overlap)}/{MAX_ARTISTS}")
