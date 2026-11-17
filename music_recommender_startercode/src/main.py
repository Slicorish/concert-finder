"""
Command line runner for the music recommender.

Default: the Phase 4 report. For a profile (and optional city) it prints the
recommended artists, their upcoming concerts with SeatGeek ticket/resale
links, their recent setlist with Spotify links, and alerts for shows it hasn't
shown you before.

    python3 -m src.main hip_hop_head                      # shows anywhere
    python3 -m src.main hip_hop_head "Los Angeles" --state CA
    python3 -m src.main pop_happy --zip 90012 --radius 30     # shows within 30 miles of a ZIP
    python3 -m src.main hip_hop_head "Los Angeles" --agent   # Gemini picks the tool calls
    python3 -m src.main hip_hop_head --songs              # Phase 1 top-5 songs
    python3 -m src.main hip_hop_head --artists            # Phase 2 top-5 artists
"""

import argparse
import sys
from typing import List, Optional

from src.alerts import format_alerts
from src.artists import recommend_artists
from src.guardrails import ProfileError, validate_postal_code, validate_profile
from src.pipeline import DEFAULT_WANT, PipelineResult, run_report
from src.profiles import PROFILES, describe  # noqa: F401 - PROFILES is re-exported for tests
from src.recommender import SONGS_CSV, load_catalog, load_songs, recommend_songs  # noqa: F401 - re-exported for tests

MAX_SETLIST_SONGS = 8
MAX_TOP_TRACKS = 3
MAX_REASONS = 4  # scoring reasons shown per artist

WIDTH = 60
BAR_LEN = 20


def format_recommendation(rank: int, song: dict, score: float, explanation: str) -> str:
    """Renders one recommendation as a small card: title, score bar, reasons."""
    filled = round(score * BAR_LEN)
    bar = "█" * filled + "░" * (BAR_LEN - filled)
    lines = [
        "─" * WIDTH,
        f"#{rank}  {song['title']}",
        f"    {song['artist']} · {song['genre']} · {song['mood']}",
        f"    Score: {score:.2f} / 1.00  {bar}",
        "    Why:",
    ]
    lines += [f"      • {reason}" for reason in explanation.split("; ")]
    return "\n".join(lines)


def print_artists(user_prefs: dict, songs: list) -> None:
    """Prints the top 5 artists for a profile with their best matching songs."""
    picks = recommend_artists(user_prefs, songs, k=5)
    print("=" * WIDTH)
    print(f"TOP {len(picks)} ARTISTS  ({len(songs)} songs scanned, ranked by best song)")
    print(f"Profile: {describe(user_prefs)}")
    print("=" * WIDTH)
    for rank, pick in enumerate(picks, start=1):
        print("─" * WIDTH)
        print(f"#{rank}  {pick.artist}  ({pick.score:.2f}, {pick.song_count} song(s) in catalog)")
        for song, score, explanation in pick.songs:
            print(f"    • {song['title']} · {song['genre']} · {song['mood']} · {score:.2f}")
            print(f"        {explanation}")
    print("─" * WIDTH)


def print_songs(user_prefs: dict, songs: list) -> None:
    """Prints the top 5 songs for a profile (the Phase 1 view)."""
    recommendations = recommend_songs(user_prefs, songs, k=5)
    print("=" * WIDTH)
    print(f"TOP {len(recommendations)} RECOMMENDATIONS  ({len(songs)} songs scanned)")
    print(f"Profile: {describe(user_prefs)}")
    print("=" * WIDTH)
    for rank, (song, score, explanation) in enumerate(recommendations, start=1):
        print(format_recommendation(rank, song, score, explanation))
    print("─" * WIDTH)


def _when(event: dict) -> str:
    if event.get("date_tbd") or not event.get("datetime_local"):
        return "date TBA"
    return event["datetime_local"].replace("T", " ")[:16]


def format_report(result: PipelineResult, alert_lines: Optional[List[str]] = None) -> str:
    """Renders the pipeline result: alerts, then one block per artist, then skips."""
    prefs = PROFILES.get(result.profile, {})
    out = ["=" * WIDTH, f"{result.profile}  ·  {describe(prefs)}  ·  shows {result.location}", "=" * WIDTH]
    if alert_lines:
        out += alert_lines + [""]
    if not result.reports:
        out.append(f"No recommended artist could be verified on Spotify, so none are shown "
                   f"({len(result.skipped)} checked; reasons below).")
    elif result.no_shows_found:
        out.append(f"No upcoming shows {result.location} for the top {len(result.skipped) + len(result.reports)} "
                   "artists checked. Here are your top artists anyway.")

    for r in result.reports:
        pick = r.pick
        out += ["─" * WIDTH, f"#{r.rank}  {pick.artist}  (match {pick.score:.2f})"]
        song, _, why = pick.songs[0]
        reasons = why.split("; ")
        why = "; ".join(reasons[:MAX_REASONS]) + (" ..." if len(reasons) > MAX_REASONS else "")
        out.append(f"    Why: \"{song['title']}\" ({song['genre']} · {song['mood']}): {why}")

        sp = r.spotify
        if sp.get("ok"):
            guess = "" if sp["artist"]["exact_match"] else "  (closest Spotify match)"
            out.append(f"    Spotify: {sp['artist']['url']}{guess}")
            tracks = ", ".join(t["name"] for t in sp["top_tracks"][:MAX_TOP_TRACKS])
            if tracks:
                out.append(f"    Top tracks: {tracks}")
        else:
            out.append(f"    Spotify: unavailable ({sp.get('error')})")

        c = r.concerts
        if not c.get("ok"):
            out.append(f"    Concerts: lookup failed ({c.get('error')})")
        elif not c["events"]:
            out.append(f"    Concerts: none listed {result.location}")
        else:
            label = "  [SAMPLE DATA, not real shows]" if c.get("mock") else ""
            out.append(f"    Upcoming shows ({len(c['events'])}){label}:")
            for e in c["events"]:
                place = ", ".join(p for p in (e.get("venue"), e.get("city"), e.get("state")) if p)
                out.append(f"      • {_when(e)}  {place}")
                out.append(f"          Tickets / resale (SeatGeek): {e.get('url') or 'no link'}")

        sl = r.setlist
        if not sl.get("ok"):
            out.append(f"    Setlist: unavailable ({sl.get('error')})")
        else:
            s = sl.get("setlist")
            if sl["source"] == "setlist.fm" and s:
                out.append(f"    Recent setlist ({s['date']}, {s['venue']}, {s['city']}): {s['url']}")
                for t in sl["tracks"][:MAX_SETLIST_SONGS]:
                    out.append(f"      {t['song']}: {t['spotify']['url']}")
                if len(sl["tracks"]) > MAX_SETLIST_SONGS:
                    out.append(f"      ... {len(sl['tracks']) - MAX_SETLIST_SONGS} more on setlist.fm")
            else:
                out.append("    Setlist: none usable on setlist.fm; Spotify playlists instead:")
                for p in sl["playlists"]:
                    out.append(f"      {p['name']}: {p['url']}")
                if not sl["playlists"]:
                    out.append("      (none found)")

    out.append("─" * WIDTH)
    if result.skipped:
        out.append("Skipped (checked, then moved on to the next artist):")
        out += [f"   #{s.rank} {s.artist}: {s.reason}" for s in result.skipped]
    return "\n".join(out)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.main",
        description="Recommend artists for a taste profile and find their concerts, setlists and tickets.",
    )
    parser.add_argument("profile", nargs="?", default="late_night_focus", choices=PROFILES,
                        metavar="profile", help=f"one of: {', '.join(PROFILES)}")
    parser.add_argument("city", nargs="?", help='optional city to find shows near, e.g. "Los Angeles"')
    parser.add_argument("--state", help="optional two-letter US state, e.g. CA")
    parser.add_argument("--zip", dest="postal_code",
                        help="find shows near a ZIP code instead of an exact city name, e.g. 90012")
    parser.add_argument("--radius", type=int, default=50, help="miles around --zip to search (default 50)")
    parser.add_argument("--want", type=int, default=DEFAULT_WANT, help="artists with shows to find (default 3)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--agent", action="store_true", help="let the Gemini agent choose the tool calls")
    mode.add_argument("--songs", action="store_true", help="only print the top 5 songs")
    mode.add_argument("--artists", action="store_true", help="only print the top 5 artists")
    parser.add_argument("--no-alerts", action="store_true", help="don't check for or record new shows")
    parser.add_argument("--demo", action="store_true", help="use sample data instead of the real APIs (no keys needed)")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> None:
    """Parses the command line and prints the chosen view."""
    args = parse_args(argv)
    user_prefs = PROFILES[args.profile]
    songs = load_catalog()
    try:
        validate_profile(user_prefs, songs, name=args.profile)
    except ProfileError as e:
        print(e, file=sys.stderr)
        sys.exit(2)

    if args.songs:
        print_songs(user_prefs, songs)
        return
    if args.artists:
        print_artists(user_prefs, songs)
        return
    if args.postal_code:
        try:
            validate_postal_code(args.postal_code, args.radius)
        except ValueError as e:
            print(e, file=sys.stderr)
            sys.exit(2)
        if args.agent:
            print("--zip isn't supported with --agent (the agent searches by city name).", file=sys.stderr)
            sys.exit(2)
    if args.agent:
        from src.agent import TRACE_PATH, run_agent

        print(f"Running the Gemini agent for {args.profile}... (this makes several API calls)\n")
        run = run_agent(args.profile, args.city, args.state)
        print(run.final or f"Agent failed: {run.error or run.stop_reason}")
        print(f"\n({run.tool_calls} tool calls; trace appended to {TRACE_PATH.name} in logs/)")
        return

    where = "sample data, no API calls" if args.demo else "checks SeatGeek, Spotify and setlist.fm"
    print(f"Finding artists and shows for {args.profile}... ({where})\n")
    report = run_report(args.profile, args.city, args.state, want=args.want,
                        check_new_shows=not args.no_alerts, demo=args.demo,
                        postal_code=args.postal_code, range_mi=args.radius)
    print(format_report(report.result, format_alerts(report.alerts) if report.alerts else None))

if __name__ == "__main__":
    main(sys.argv[1:])
