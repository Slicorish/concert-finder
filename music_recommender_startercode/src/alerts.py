"""
Show alerts (Phase 4): tell a user about new upcoming shows by their top artists.

concerts.get_events() answers "does this artist have upcoming shows?". This
module runs that check for a profile's top artists, optionally near a city,
and remembers which event IDs it has already shown, so each show is announced
once.

State lives in data/alerts_seen.json (git-ignored), one entry per profile:

    {"hip_hop_head": {"seen": ["kendrick lamar::6512345", ...], "last_checked": "..."}}

Keys are "<artist>::<event id>" so the same festival appearing under two
recommended artists alerts once per artist, and SEATGEEK_MOCK's sample IDs
(mock-1, mock-2 for every artist) don't collide.

The first check for a profile finds every listed show "new". After that, only
shows that appear later are reported.

    python3 -m src.alerts hip_hop_head --city "Los Angeles"
"""

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from src import concerts
from src.artists import recommend_artists

STATE_PATH = Path(__file__).resolve().parent.parent / "data" / "alerts_seen.json"
DEFAULT_TOP_N = 5


@dataclass
class Alert:
    artist: str
    event: Dict

    @property
    def key(self) -> str:
        return event_key(self.artist, self.event)


@dataclass
class AlertReport:
    profile: str
    alerts: List[Alert]
    first_check: bool                      # no saved state for this profile yet
    errors: Dict[str, str] = field(default_factory=dict)  # artist -> lookup error


def event_key(artist: str, event: Dict) -> str:
    return f"{artist.casefold()}::{event.get('id')}"


class AlertStore:
    """The set of already-shown event keys per profile, backed by a JSON file."""

    def __init__(self, path: Path = STATE_PATH):
        self.path = Path(path)
        self._data: Dict[str, Dict] = self._load()

    def _load(self) -> Dict[str, Dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            # A corrupt file shouldn't break the app; worst case, alerts repeat once.
            return {}

    def has_profile(self, profile: str) -> bool:
        return profile in self._data

    def seen(self, profile: str) -> set:
        return set(self._data.get(profile, {}).get("seen", []))

    def mark_seen(self, profile: str, keys) -> None:
        entry = self._data.setdefault(profile, {"seen": []})
        entry["seen"] = sorted(set(entry.get("seen", [])) | set(keys))
        entry["last_checked"] = datetime.now().isoformat(timespec="seconds")
        self._save()

    def reset(self, profile: Optional[str] = None) -> None:
        if profile is None:
            self._data = {}
        else:
            self._data.pop(profile, None)
        self._save()

    def _save(self) -> None:
        # Write to a temp file and rename, so a crash never leaves half a file.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)


def new_events(
    profile: str,
    events_by_artist: Dict[str, List[Dict]],
    store: AlertStore,
    mark_seen: bool = True,
) -> AlertReport:
    """
    Compares already-fetched events against the store and returns the unseen
    ones, soonest first. With mark_seen=True they are saved as seen, so the
    next call won't report them again.
    """
    first = not store.has_profile(profile)
    seen = store.seen(profile)
    alerts = [
        Alert(artist, e)
        for artist, events in events_by_artist.items()
        for e in events
        if event_key(artist, e) not in seen
    ]
    alerts.sort(key=lambda a: (a.event.get("datetime_local") or "", a.artist))
    if mark_seen:
        store.mark_seen(profile, (a.key for a in alerts))
    return AlertReport(profile, alerts, first)


def check_alerts(
    profile: str,
    user_prefs: Dict,
    songs: List[Dict],
    city: Optional[str] = None,
    state: Optional[str] = None,
    top_n: int = DEFAULT_TOP_N,
    store: Optional[AlertStore] = None,
    events_fn=concerts.get_events,
    mark_seen: bool = True,
    prefetched: Optional[Dict[str, List[Dict]]] = None,
) -> AlertReport:
    """
    Checks the profile's top `top_n` artists for shows and returns the ones not
    shown before.

    `prefetched` maps artist -> events already fetched with the same city and
    state (the pipeline's events_by_artist). Those artists aren't looked up again,
    so main.py only calls SeatGeek for top artists the pipeline didn't reach.
    """
    store = store or AlertStore()
    prefetched = prefetched or {}
    events_by_artist, errors = {}, {}
    for pick in recommend_artists(user_prefs, songs, k=top_n):
        if pick.artist in prefetched:
            events_by_artist[pick.artist] = prefetched[pick.artist]
            continue
        result = events_fn(pick.artist, city=city, state=state)
        if result.get("ok"):
            events_by_artist[pick.artist] = result.get("events", [])
        else:
            errors[pick.artist] = result.get("error", "unknown error")
    report = new_events(profile, events_by_artist, store, mark_seen)
    report.errors = errors
    return report


def format_alerts(report: AlertReport) -> List[str]:
    """Lines for the CLI. Empty alerts still get one line so the user knows it ran."""
    if not report.alerts:
        lines = ["🔔 No new shows since your last check."]
    else:
        heading = "first check, all listed shows" if report.first_check else "since your last check"
        lines = [f"🔔 {len(report.alerts)} NEW SHOW(S) ({heading})"]
        for a in report.alerts:
            e = a.event
            when = (e.get("datetime_local") or "date TBA").replace("T", " ")[:16]
            place = ", ".join(p for p in (e.get("venue"), e.get("city"), e.get("state")) if p)
            mock = "  [SAMPLE DATA]" if str(e.get("id", "")).startswith("mock-") else ""
            lines.append(f"   • {a.artist}: {when} · {place}{mock}")
            if e.get("url"):
                lines.append(f"       {e['url']}")
    for artist, err in report.errors.items():
        lines.append(f"   (couldn't check {artist}: {err})")
    return lines


if __name__ == "__main__":
    import argparse

    from src.profiles import PROFILES
    from src.recommender import load_songs

    parser = argparse.ArgumentParser(description="Check a profile's top artists for new shows.")
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--city")
    parser.add_argument("--state")
    parser.add_argument("--top", type=int, default=DEFAULT_TOP_N, help="artists to check (3-5)")
    parser.add_argument("--reset", action="store_true", help="forget shown events for this profile first")
    args = parser.parse_args()

    store = AlertStore()
    if args.reset:
        store.reset(args.profile)
    songs = load_songs(str(Path(__file__).resolve().parent.parent / "data" / "songs.csv"))
    report = check_alerts(args.profile, PROFILES[args.profile], songs, args.city, args.state,
                          top_n=args.top, store=store)
    print("\n".join(format_alerts(report)))
