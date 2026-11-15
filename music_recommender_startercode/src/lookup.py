"""
Runs every Phase 3 tool for one artist and keeps whatever succeeds.

Each tool already returns {"ok": False, "error": ...} instead of raising. This
runner adds two more guards: the tools run in parallel, and anything still
running after DEADLINE seconds is reported as timed out, so one hung service
can't hold up the others.

    python3 -m src.lookup "Kendrick Lamar" --city "Los Angeles" --state CA
"""

from concurrent.futures import ThreadPoolExecutor, wait
from typing import Callable, Dict, Iterable, Optional

from src import concerts, setlists, spotify

DEADLINE = 60  # seconds for the whole lookup
TOOLS = ("spotify", "concerts", "setlist")


def look_up_artist(
    artist: str,
    city: Optional[str] = None,
    state: Optional[str] = None,
    deadline: float = DEADLINE,
    tools: Iterable[str] = TOOLS,
) -> Dict[str, Dict]:
    """
    Returns {tool name: result} for each requested tool (all three by default);
    every result has an "ok" key. The pipeline passes tools=("spotify", "setlist")
    because it has already fetched concerts.
    """
    available: Dict[str, Callable[[], Dict]] = {
        "spotify": lambda: spotify.artist_with_top_tracks(artist),
        "concerts": lambda: concerts.get_events(artist, city=city, state=state),
        "setlist": lambda: setlists.setlist_with_links(artist),
    }
    jobs = {name: available[name] for name in tools}

    pool = ThreadPoolExecutor(max_workers=max(1, len(jobs)))
    futures = {name: pool.submit(job) for name, job in jobs.items()}
    wait(futures.values(), timeout=deadline)
    # Don't wait on stragglers; their threads finish in the background.
    pool.shutdown(wait=False, cancel_futures=True)

    results = {}
    for name, future in futures.items():
        if not future.done():
            results[name] = {"ok": False, "error": f"{name} took longer than {deadline:.0f}s"}
        elif future.exception() is not None:  # tools shouldn't raise, but be safe
            results[name] = {"ok": False, "error": f"{name} failed ({type(future.exception()).__name__})"}
        else:
            results[name] = future.result()
    return results


def _print_report(artist: str, results: Dict[str, Dict]) -> None:
    print(f"\n=== {artist} ===")
    for name, r in results.items():
        if not r["ok"]:
            print(f"\n[{name}] FAILED: {r['error']}")
            continue
        print(f"\n[{name}]")
        if name == "spotify":
            guess = "" if r["artist"]["exact_match"] else "  (closest match, not exact)"
            print(f"  {r['artist']['name']}  {r['artist']['url']}{guess}")
            print(f"  top tracks (via {r['top_tracks_source']}):")
            for t in r["top_tracks"]:
                print(f"    - {t['name']}  {t['url']}")
        elif name == "concerts":
            label = " (MOCK DATA)" if r["mock"] else ""
            print(f"  matched by {r['matched_by']}{label}, {len(r['events'])} event(s)")
            for e in r["events"]:
                print(f"    - {e['datetime_local']}  {e['venue']}, {e['city']}  {e['url']}")
        elif name == "setlist":
            print(f"  source: {r['source']}")
            if r["setlist"]:
                s = r["setlist"]
                print(f"  {s['date']}  {s['venue']}, {s['city']}  {s['url']}")
            for t in r["tracks"]:
                print(f"    - {t['song']}  {t['spotify']['url']}")
            if r["unmatched"]:
                print(f"    not on Spotify: {', '.join(r['unmatched'])}")
            for p in r["playlists"]:
                print(f"    playlist: {p['name']}  {p['url']}")
            for n in r["notes"]:
                print(f"    note: {n}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run every Phase 3 tool for one artist.")
    parser.add_argument("artist")
    parser.add_argument("--city")
    parser.add_argument("--state")
    args = parser.parse_args()
    _print_report(args.artist, look_up_artist(args.artist, args.city, args.state))
