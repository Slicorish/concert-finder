"""
Orchestration (Phase 4): profile -> recommender -> artists -> each tool.

This is the fixed, non-LLM path. src/agent.py does the same job with Gemini
choosing the tool calls, and this module is the baseline to compare it with.

0. Validate the profile (Phase 5 input guardrail, src/guardrails.py). An
   invalid profile raises ProfileError before any API call.
1. Rank every artist for the profile (src/artists.rank_artists).
2. Walk down that ranking, checking SeatGeek for upcoming shows (optionally
   near a city). An artist with no shows, or whose lookup fails, is skipped
   and the next artist is tried, until `want` artists with shows are found or
   `max_candidates` artists have been checked.
3. For each kept artist, run the Spotify and setlist tools in parallel.
4. Output guardrail (Phase 5): an artist is shown only if it resolves on
   Spotify (src/guardrails.check_spotify). One that doesn't is skipped with
   the reason, and the walk continues down the ranking to fill its slot.

If no verified candidate has shows, the top `want` verified artists are still
returned, without concerts, so the user gets recommendations and setlists anyway.
"""

from concurrent.futures import ThreadPoolExecutor
from functools import partial
from itertools import islice
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable, Dict, List, Optional

from src import concerts, lookup
from src.artists import ArtistPick, rank_artists
from src.guardrails import check_spotify, validate_postal_code, validate_profile

if TYPE_CHECKING:
    from src.alerts import AlertReport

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
    # Set for a ZIP code search, e.g. "within 50 mi of 90012".
    near: Optional[str] = None

    @property
    def location(self) -> str:
        if self.near:
            return self.near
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
    near: Optional[str] = None,
) -> PipelineResult:
    """
    Runs the whole recommendation-to-concerts pipeline for one profile.

    Raises guardrails.ProfileError if the profile is invalid, before any API
    call. `events_fn` and `lookup_fn` default to the real tools and are
    parameters so tests can pass fakes. `near` labels a ZIP code search
    (the ZIP itself is bound into events_fn by run_report).
    """
    if want < 1 or max_candidates < want:
        raise ValueError("need 1 <= want <= max_candidates")
    validate_profile(user_prefs, songs, name=profile)
    if near:
        where = near
    elif city or state:
        where = f"near {', '.join(p for p in (city, state) if p)}"
    else:
        where = "in the next year"

    skipped: Dict[str, Skipped] = {}   # by artist, in the order they were passed over
    events_by_artist: Dict[str, List[Dict]] = {}

    def enrich(entry) -> ArtistReport:
        rank, pick, concert_result = entry
        extra = lookup_fn(pick.artist, city=city, state=state, tools=("spotify", "setlist"))
        return ArtistReport(rank, pick, concert_result, extra["spotify"], extra["setlist"])

    def verified(batch: List[tuple]) -> List[ArtistReport]:
        """Enriches a batch in parallel; keeps only artists that resolve on Spotify."""
        with ThreadPoolExecutor(max_workers=len(batch) or 1) as pool:
            reports = list(pool.map(enrich, batch))
        good = []
        for r in reports:
            reason = check_spotify(r.pick.artist, r.spotify)
            if reason:
                prior = skipped.get(r.pick.artist)
                reason = f"{prior.reason}; {reason}" if prior else reason
                skipped[r.pick.artist] = Skipped(r.rank, r.pick.artist, reason)
            else:
                good.append(r)
        return good

    # Walk the ranking. Collect just enough artists with shows to fill the
    # open slots, verify them on Spotify together, and repeat until `want`
    # verified artists are found or the candidates run out.
    candidates = enumerate(islice(rank_artists(user_prefs, songs), max_candidates), start=1)
    checked: List[tuple] = []       # every (rank, pick, result), for the no-shows fallback
    reports: List[ArtistReport] = []
    exhausted = False
    while len(reports) < want and not exhausted:
        batch: List[tuple] = []
        while len(batch) < want - len(reports):
            entry = next(candidates, None)
            if entry is None:
                exhausted = True
                break
            rank, pick = entry
            result = events_fn(pick.artist, city=city, state=state)
            checked.append((rank, pick, result))
            if result.get("ok"):
                events_by_artist[pick.artist] = result.get("events", [])
            reason = _skip_reason(result, where)
            if reason:
                skipped[pick.artist] = Skipped(rank, pick.artist, reason)
            else:
                batch.append((rank, pick, result))
        if batch:
            reports += verified(batch)

    no_shows = not reports
    if no_shows:
        # Fallback of the fallback: no verified artist has shows, so show the
        # top verified artists without concerts. Artists that already failed
        # the Spotify check aren't retried.
        pool = [e for e in checked if e[1].artist in skipped
                and "Spotify" not in skipped[e[1].artist].reason]
        while len(reports) < want and pool:
            batch, pool = pool[:want - len(reports)], pool[want - len(reports):]
            reports += verified(batch)
        for r in reports:
            skipped.pop(r.pick.artist, None)

    reports.sort(key=lambda r: r.rank)
    skipped_list = sorted(skipped.values(), key=lambda s: s.rank)
    return PipelineResult(profile, city, state, reports, skipped_list, no_shows, events_by_artist, near)


@dataclass
class Report:
    """What the CLI and the Streamlit app show for one request."""
    result: PipelineResult
    alerts: Optional["AlertReport"]  # None when alerts were turned off
    demo: bool = False


def run_report(
    profile: str,
    city: Optional[str] = None,
    state: Optional[str] = None,
    want: int = DEFAULT_WANT,
    check_new_shows: bool = True,
    demo: bool = False,
    postal_code: Optional[str] = None,
    range_mi: int = 50,
) -> Report:
    """
    The full request behind both front ends: validate the profile, run the
    pipeline, then check the top 5 artists for shows not seen before (reusing
    the events the pipeline already fetched).

    demo=True swaps in the sample-data fakes from src/fakes.py, needs no API
    keys, and doesn't record alerts as seen. Raises ProfileError for an
    invalid profile and KeyError for an unknown profile name.

    postal_code searches for shows within `range_mi` miles of a ZIP code
    instead of an exact city name (a city search for "Los Angeles" misses
    venues in Inglewood or Pasadena). When it's given, city and state are ignored.
    """
    from src import alerts, fakes
    from src.profiles import PROFILES
    from src.recommender import load_catalog

    prefs, songs = PROFILES[profile], load_catalog()
    near = None
    if postal_code:
        postal_code = validate_postal_code(postal_code, range_mi)
        city = state = None
        near = f"within {range_mi} mi of {postal_code}"
    if demo:
        tools = {"events_fn": fakes.fake_events(), "lookup_fn": fakes.fake_lookup()}
    elif postal_code:
        tools = {"events_fn": partial(concerts.get_events, postal_code=postal_code, range_mi=range_mi)}
    else:
        tools = {}
    result = run_pipeline(profile, prefs, songs, city, state, want=want, near=near, **tools)
    alert_report = None
    if check_new_shows:
        events_kw = {"events_fn": tools["events_fn"]} if "events_fn" in tools else {}
        alert_report = alerts.check_alerts(profile, prefs, songs, city, state, mark_seen=not demo,
                                           prefetched=result.events_by_artist, **events_kw)
    return Report(result, alert_report, demo)
