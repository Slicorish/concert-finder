"""
Orchestration (Phase 4): profile -> recommender -> artists -> each tool.

This is the fixed, non-LLM path. src/agent.py does the same job with Gemini
choosing the tool calls, and this module is the baseline to compare it with.

1. Rank every artist for the profile (src/artists.rank_artists).
2. Walk down that ranking, checking SeatGeek for upcoming shows (optionally
   near a city). An artist with no shows, or whose lookup fails, is skipped
   and the next artist is tried, until `want` artists with shows are found or
   `max_candidates` artists have been checked.
3. For each kept artist, run the Spotify and setlist tools in parallel.

If no candidate has shows, the top `want` artists are still returned, without
concerts, so the user gets their recommendations and setlists anyway.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from src import concerts, lookup
from src.artists import ArtistPick, rank_artists

DEFAULT_WANT = 3          # artists with shows to return
DEFAULT_MAX_CANDIDATES = 10  # how far down the ranking to look for shows

EventsFn = Callable[..., Dict]
LookupFn = Callable[..., Dict[str, Dict]]


@dataclass
class ArtistReport:
    """Everything the pipeline found for one artist."""
    rank: int        # 1-based position in the full artist ranking
    pick: ArtistPick
    concerts: Dict   # concerts.get_events() result
    spotify: Dict    # spotify.artist_with_top_tracks() result
    setlist: Dict    # setlists.setlist_with_links() result

    @property
    def events(self) -> List[Dict]:
        return self.concerts.get("events", []) if self.concerts.get("ok") else []


@dataclass
class Skipped:
    """An artist the pipeline checked and passed over, and why."""
    rank: int
    artist: str
    reason: str


@dataclass
class PipelineResult:
    profile: str
    city: Optional[str]
    state: Optional[str]
    reports: List[ArtistReport]
    skipped: List[Skipped] = field(default_factory=list)
    # True when no checked artist had shows and `reports` holds the top
    # artists without concerts instead.
    no_shows_found: bool = False
    # Every events list fetched, by artist, including the artists that were
    # skipped. The alert system reads this so it doesn't call SeatGeek again.
    events_by_artist: Dict[str, List[Dict]] = field(default_factory=dict)

    @property
    def location(self) -> str:
        return ", ".join(p for p in (self.city, self.state) if p) or "anywhere"


def _skip_reason(result: Dict, where: str) -> Optional[str]:
    """Why an artist should be skipped, or None if they have shows."""
    if not result.get("ok"):
        return f"concert lookup failed: {result.get('error', 'unknown error')}"
    if not result.get("events"):
        return f"no upcoming shows {where}"
    return None


def run_pipeline(
    profile: str,
    user_prefs: Dict,
    songs: List[Dict],
    city: Optional[str] = None,
    state: Optional[str] = None,
    want: int = DEFAULT_WANT,
    max_candidates: int = DEFAULT_MAX_CANDIDATES,
    events_fn: EventsFn = concerts.get_events,
    lookup_fn: LookupFn = lookup.look_up_artist,
) -> PipelineResult:
    """
    Runs the whole recommendation-to-concerts pipeline for one profile.

    `events_fn` and `lookup_fn` default to the real tools and are parameters
    so tests can pass fakes.
    """
    if want < 1 or max_candidates < want:
        raise ValueError("need 1 <= want <= max_candidates")
    where = f"near {', '.join(p for p in (city, state) if p)}" if (city or state) else "in the next year"

    kept: List[tuple] = []          # (rank, pick, concerts result)
    checked: List[tuple] = []       # every (rank, pick, result), for the no-shows fallback
    skipped: List[Skipped] = []
    events_by_artist: Dict[str, List[Dict]] = {}

    for rank, pick in enumerate(rank_artists(user_prefs, songs), start=1):
        if rank > max_candidates or len(kept) == want:
            break
        result = events_fn(pick.artist, city=city, state=state)
        checked.append((rank, pick, result))
        if result.get("ok"):
            events_by_artist[pick.artist] = result.get("events", [])
        reason = _skip_reason(result, where)
        if reason:
            skipped.append(Skipped(rank, pick.artist, reason))
        else:
            kept.append((rank, pick, result))

    no_shows = not kept
    if no_shows:
        # Fallback of the fallback: nobody has shows, so show the top artists
        # anyway. They were all skipped above, so take them back out.
        kept = checked[:want]
        kept_names = {pick.artist for _, pick, _ in kept}
        skipped = [s for s in skipped if s.artist not in kept_names]

    def enrich(entry) -> ArtistReport:
        rank, pick, concert_result = entry
        extra = lookup_fn(pick.artist, city=city, state=state, tools=("spotify", "setlist"))
        return ArtistReport(rank, pick, concert_result, extra["spotify"], extra["setlist"])

    with ThreadPoolExecutor(max_workers=len(kept) or 1) as pool:
        reports = list(pool.map(enrich, kept))

    return PipelineResult(profile, city, state, reports, skipped, no_shows, events_by_artist)
