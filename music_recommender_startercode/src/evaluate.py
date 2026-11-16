"""
Reliability evaluation (Phase 5).

Runs predefined profiles through the full pipeline and prints a pass/fail
summary, then runs each guardrail against known-bad input and records
input -> behavior -> result.

    python3 -m src.evaluate                      # live: SeatGeek, Spotify, setlist.fm
    python3 -m src.evaluate --offline            # fakes, no network or keys
    python3 -m src.evaluate --out logs/phase5_eval.md   # also save the report

Checks per profile:
- profile valid:    the input guardrail accepts it
- artists found:    the pipeline returned `want` artists
- events returned:  at least one shown artist has upcoming shows
- links valid:      every shown link is well formed for its service (Spotify
                    artist/track/playlist, SeatGeek event, setlist.fm)
- spotify verified: every shown artist passes the output guardrail

Exit code is 0 only if every check passes.
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from src import pipeline
from src.guardrails import ProfileError, check_spotify, validate_profile
from src.profiles import PROFILES
from src.recommender import load_songs

SONGS_CSV = Path(__file__).resolve().parent.parent / "data" / "songs.csv"
EVAL_PROFILES = ("hip_hop_head", "pop_happy", "metalhead", "sad_songwriter")
WANT = 3

LINK_PATTERNS = {
    "spotify artist": re.compile(r"^https://open\.spotify\.com/artist/[A-Za-z0-9]+$"),
    "spotify track": re.compile(r"^https://open\.spotify\.com/track/[A-Za-z0-9]+$"),
    "spotify playlist": re.compile(r"^https://open\.spotify\.com/playlist/[A-Za-z0-9]+$"),
    "seatgeek event": re.compile(r"^https://(www\.)?seatgeek\.com/\S+$"),
    "setlist.fm": re.compile(r"^https://(www\.)?setlist\.fm/\S+$"),
}


@dataclass
class Check:
    name: str
    passed: bool
    detail: str


# --- profile checks -----------------------------------------------------------

def _links(report: pipeline.ArtistReport) -> List[Tuple[str, Optional[str]]]:
    """(kind, url) for every link the CLI would show for this artist."""
    links = []
    if report.spotify.get("ok"):
        links.append(("spotify artist", report.spotify["artist"].get("url")))
        links += [("spotify track", t.get("url")) for t in report.spotify.get("top_tracks", [])]
    links += [("seatgeek event", e.get("url")) for e in report.events]
    sl = report.setlist
    if sl.get("ok"):
        if sl.get("setlist"):
            links.append(("setlist.fm", sl["setlist"].get("url")))
        links += [("spotify track", t["spotify"].get("url")) for t in sl.get("tracks", [])]
        links += [("spotify playlist", p.get("url")) for p in sl.get("playlists", [])]
    return links


def evaluate_profile(name: str, songs: List[Dict], run: Callable[..., pipeline.PipelineResult],
                     city: Optional[str] = None, state: Optional[str] = None
                     ) -> Tuple[List[Check], Optional[pipeline.PipelineResult]]:
    prefs = PROFILES[name]
    try:
        validate_profile(prefs, songs, name=name)
    except ProfileError as e:
        return [Check("profile valid", False, str(e))], None
    checks = [Check("profile valid", True, f"{prefs['genre']} / {prefs['mood']}")]

    result = run(name, prefs, songs, city, state, want=WANT)
    shown = [r.pick.artist for r in result.reports]
    checks.append(Check("artists found", len(shown) == WANT,
                        f"{len(shown)}/{WANT}: {', '.join(shown) or 'none'}"))

    with_shows = [r for r in result.reports if r.events]
    total = sum(len(r.events) for r in with_shows)
    mock = any(r.concerts.get("mock") for r in with_shows)
    checks.append(Check("events returned", bool(with_shows),
                        f"{total} event(s) across {len(with_shows)} artist(s)"
                        + (" [SAMPLE DATA]" if mock else "")))

    links = [link for r in result.reports for link in _links(r)]
    bad = [f"{kind}: {url!r}" for kind, url in links if not url or not LINK_PATTERNS[kind].match(url)]
    checks.append(Check("links valid", bool(links) and not bad,
                        f"{len(links) - len(bad)}/{len(links)} well formed"
                        + (f"; bad: {'; '.join(bad[:3])}" if bad else "")))

    unverified = [f"{r.pick.artist} ({why})" for r in result.reports
                  if (why := check_spotify(r.pick.artist, r.spotify))]
    dropped = [s for s in result.skipped if "Spotify" in s.reason]
    checks.append(Check("spotify verified", not unverified,
                        f"{len(shown) - len(unverified)}/{len(shown)} shown artists resolve"
                        + (f"; {len(dropped)} dropped by guardrail" if dropped else "")
                        + (f"; UNVERIFIED: {', '.join(unverified)}" if unverified else "")))
    return checks, result


# --- guardrail scenarios --------------------------------------------------------

@dataclass
class Scenario:
    guardrail: str
    input: str
    behavior: str
    result: str
    passed: bool


BAD_PROFILES = [
    ("unknown genre (typo)", {**PROFILES["pop_happy"], "genre": "hiphop"}),
    ("unknown mood", {**PROFILES["pop_happy"], "mood": "angry"}),
    ("energy out of range", {**PROFILES["pop_happy"], "energy": 1.5}),
    ("popularity on 0-1 scale", {**PROFILES["pop_happy"], "popularity": 0.85}),
    ("number given as string", {**PROFILES["pop_happy"], "tempo_bpm": "fast"}),
    ("missing required key", {k: v for k, v in PROFILES["pop_happy"].items() if k != "mood"}),
    ("unknown key (typo)", {**PROFILES["pop_happy"], "enrgy": 0.8}),
    ("not a dict", ["pop", "happy"]),
]


def input_scenarios(songs: List[Dict], run: Callable[..., pipeline.PipelineResult]) -> List[Scenario]:
    out = []
    good = PROFILES["pop_happy"]
    try:
        validate_profile(good, songs, name="pop_happy")
        out.append(Scenario("input", "pop_happy (valid)", "accepted", "pipeline may run", True))
    except ProfileError as e:
        out.append(Scenario("input", "pop_happy (valid)", "rejected", str(e), False))

    for label, prefs in BAD_PROFILES:
        calls = []
        def spy(*a, **k):  # the pipeline must not reach any API for bad input
            calls.append(a)
            return {"ok": True, "events": []}
        try:
            run("custom", prefs, songs, events_fn=spy)
            out.append(Scenario("input", label, "accepted", "bad profile reached the pipeline", False))
        except ProfileError as e:
            out.append(Scenario("input", f"{label}: {_short(prefs)}", "rejected before any API call",
                                "; ".join(e.problems), not calls))
    return out


def _short(prefs) -> str:
    if not isinstance(prefs, dict):
        return repr(prefs)
    base = PROFILES["pop_happy"]
    diff = {k: v for k, v in prefs.items() if base.get(k, object()) != v}
    missing = [k for k in base if k not in prefs]
    return ", ".join([f"{k}={v!r}" for k, v in diff.items()] + [f"no {k}" for k in missing])


def output_scenarios(songs: List[Dict]) -> List[Scenario]:
    """Feeds the pipeline fake Spotify results to show the output guardrail."""
    ranking = [p.artist for p in pipeline.rank_artists(PROFILES["pop_happy"], songs)]
    top = ranking[:4]
    cases = [
        ("not found on Spotify", {"ok": False, "error": f"No Spotify artist found for '{top[0]}'"}),
        ("fuzzy match only", {"ok": True, "artist": {"name": top[0] + " Tribute Band",
                                                     "url": "https://open.spotify.com/artist/x1",
                                                     "exact_match": False}, "top_tracks": []}),
        ("Spotify unavailable", {"ok": False, "error": "Spotify rate limit reached (HTTP 429)"}),
    ]
    out = []
    for label, bad in cases:
        lookup_fn = fake_lookup(bad_artists={top[0]: bad})
        res = pipeline.run_pipeline("pop_happy", PROFILES["pop_happy"], songs, want=3,
                                    events_fn=fake_events(top), lookup_fn=lookup_fn)
        shown = [r.pick.artist for r in res.reports]
        skip = next((s for s in res.skipped if s.artist == top[0]), None)
        ok = top[0] not in shown and len(shown) == 3 and skip is not None and shown == top[1:4]
        out.append(Scenario(
            "output", f"#1 artist {top[0]!r}: {label}",
            f"dropped #1 and backfilled with #4 ({top[3]})" if ok else "guardrail did not hold",
            f"shown: {', '.join(shown)}; skipped: {skip.reason if skip else 'none'}", ok))
    return out


# --- offline fakes -----------------------------------------------------------

def fake_events(with_shows: Optional[List[str]] = None, every: int = 2):
    """Events tool fake: artists in `with_shows` (or every `every`-th call) have a show."""
    state = {"n": 0}

    def events_fn(artist, city=None, state_=None, **_):
        state["n"] += 1
        has = artist in with_shows if with_shows is not None else state["n"] % every == 1
        slug = re.sub(r"[^a-z0-9]+", "-", artist.lower()).strip("-") or "x"
        events = [{"id": state["n"], "title": f"{artist} Live", "datetime_local": "2027-03-01T20:00:00",
                   "date_tbd": False, "venue": "Sample Arena", "city": city or "Chicago", "state": "IL",
                   "country": "US", "url": f"https://seatgeek.com/{slug}-tickets/concert/{state['n']}",
                   "performers": [artist]}] if has else []
        return {"ok": True, "artist": artist, "matched_by": "performer_id", "events": events, "mock": True}
    return events_fn


def fake_lookup(bad_artists: Optional[Dict[str, Dict]] = None):
    """Spotify + setlist fake. Artists in `bad_artists` get that Spotify result."""
    bad_artists = bad_artists or {}

    def lookup_fn(artist, city=None, state=None, tools=()):
        sid = "".join(ch for ch in artist if ch.isalnum()) or "x"
        spotify = bad_artists.get(artist) or {
            "ok": True, "artist": {"name": artist, "url": f"https://open.spotify.com/artist/{sid}",
                                   "exact_match": True},
            "top_tracks": [{"name": "Hit", "url": f"https://open.spotify.com/track/{sid}1"}],
            "top_tracks_source": "fake"}
        setlist = {"ok": True, "source": "playlist_fallback", "setlist": None, "tracks": [], "unmatched": [],
                   "playlists": [{"name": f"This Is {artist}", "url": f"https://open.spotify.com/playlist/{sid}"}],
                   "notes": []}
        return {"spotify": spotify, "setlist": setlist}
    return lookup_fn


# --- report ------------------------------------------------------------------

def _mark(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def render(mode: str, profile_checks: Dict[str, List[Check]], results: Dict, scenarios: List[Scenario]) -> str:
    lines = [f"# Phase 5 evaluation ({mode})", "", "## Pipeline runs", ""]
    names = [c.name for c in next(iter(profile_checks.values()))] if profile_checks else []
    for checks in profile_checks.values():
        names += [c.name for c in checks if c.name not in names]
    lines.append("| profile | " + " | ".join(names) + " |")
    lines.append("|---" * (len(names) + 1) + "|")
    for name, checks in profile_checks.items():
        by = {c.name: c for c in checks}
        lines.append(f"| {name} | " + " | ".join(_mark(by[n].passed) if n in by else "-" for n in names) + " |")
    for name, checks in profile_checks.items():
        lines += ["", f"### {name}"]
        lines += [f"- **{_mark(c.passed)}** {c.name}: {c.detail}" for c in checks]
        res = results.get(name)
        if res and res.skipped:
            lines.append("- skipped: " + "; ".join(f"#{s.rank} {s.artist} ({s.reason})" for s in res.skipped))

    lines += ["", "## Guardrail examples (input -> behavior -> result)", ""]
    lines += ["| | guardrail | input | behavior | result |", "|---|---|---|---|---|"]
    for s in scenarios:
        cell = lambda t: t.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {_mark(s.passed)} | {s.guardrail} | {cell(s.input)} | {cell(s.behavior)} | {cell(s.result)} |")

    all_checks = [c for cs in profile_checks.values() for c in cs]
    passed = sum(c.passed for c in all_checks) + sum(s.passed for s in scenarios)
    total = len(all_checks) + len(scenarios)
    lines += ["", f"**Summary: {passed}/{total} checks passed "
                  f"({len(profile_checks)} profiles, {len(scenarios)} guardrail examples).**"]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m src.evaluate", description=__doc__.split("\n\n")[0])
    parser.add_argument("--offline", action="store_true", help="use fakes instead of the real APIs")
    parser.add_argument("--profiles", nargs="+", default=list(EVAL_PROFILES), choices=PROFILES, metavar="P")
    parser.add_argument("--city")
    parser.add_argument("--state")
    parser.add_argument("--out", type=Path, help="also write the report to this markdown file")
    args = parser.parse_args(argv)

    songs = load_songs(str(SONGS_CSV))
    if args.offline:
        def run(*a, **k):
            k.setdefault("events_fn", fake_events())
            k.setdefault("lookup_fn", fake_lookup())
            return pipeline.run_pipeline(*a, **k)
    else:
        run = pipeline.run_pipeline

    profile_checks, results = {}, {}
    for name in args.profiles:
        print(f"Running {name}...", file=sys.stderr)
        profile_checks[name], results[name] = evaluate_profile(name, songs, run, args.city, args.state)

    scenarios = input_scenarios(songs, pipeline.run_pipeline) + output_scenarios(songs)
    report = render("offline fakes" if args.offline else "live APIs", profile_checks, results, scenarios)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report + "\n")
        print(f"\nSaved to {args.out}", file=sys.stderr)
    ok = all(c.passed for cs in profile_checks.values() for c in cs) and all(s.passed for s in scenarios)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
