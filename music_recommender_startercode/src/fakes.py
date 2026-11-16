"""
Fake SeatGeek, Spotify and setlist tools, shared by the tests, the offline
evaluation (src/evaluate.py) and the Streamlit app's demo mode.

They return the same shapes as the real tools, so run_pipeline() can't tell
the difference. Every event is marked "mock": True, so the CLI and the app
label it as sample data. Links are well formed but point at made-up IDs.

    events_fn = fake_events()            # about two thirds of artists have a show
    lookup_fn = fake_lookup()            # every artist resolves on Spotify
    run_pipeline(..., events_fn=events_fn, lookup_fn=lookup_fn)
"""

import re
import zlib
from typing import Dict, Iterable, List, Optional, Union

from src.recommender import load_catalog

VENUES = [("The Fillmore", "San Francisco", "CA"), ("Red Rocks Amphitheatre", "Morrison", "CO"),
          ("Madison Square Garden", "New York", "NY"), ("The Anthem", "Washington", "DC"),
          ("Ryman Auditorium", "Nashville", "TN"), ("House of Blues", "Chicago", "IL")]

# Per artist: a list of event dicts, an error message (the lookup fails),
# or an iterable of names that get a generated show.
Shows = Union[None, Dict[str, Union[List[Dict], str]], Iterable[str]]


def _seed(artist: str) -> int:
    """Stable across runs (unlike hash()), so demo results don't reshuffle."""
    return zlib.crc32(artist.encode())


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "x"


def _id(artist: str) -> str:
    return "".join(ch for ch in artist if ch.isalnum()) or "x"


def sample_events(artist: str, city: Optional[str] = None, state: Optional[str] = None) -> List[Dict]:
    """One to three made-up shows, in `city` if given."""
    seed = _seed(artist)
    events = []
    for i in range(1 + seed % 3):
        venue, v_city, v_state = VENUES[(seed + i) % len(VENUES)]
        if city:  # a real venue name in the wrong city looks broken
            venue = f"{city} {('Music Hall', 'Arena', 'Theatre')[(seed + i) % 3]}"
        eid = seed % 100000 * 10 + i
        events.append({
            "id": eid, "title": f"{artist} Live", "date_tbd": False,
            "datetime_local": f"2027-{(seed + 3 * i) % 12 + 1:02d}-{(seed + i) % 27 + 1:02d}T20:00:00",
            "venue": venue, "city": city or v_city, "state": state or (None if city else v_state),
            "country": "US", "url": f"https://seatgeek.com/{_slug(artist)}-tickets/concert/{eid}",
            "performers": [artist],
        })
    return events


def fake_events(shows: Shows = None):
    """
    A stand-in for concerts.get_events. With shows=None, about two thirds of
    artists (chosen by name) have shows. The returned function records each
    call as (artist, city, state) in `.calls`.
    """
    if shows is not None and not isinstance(shows, dict):
        shows = {name: None for name in shows}
    calls = []

    def events_fn(artist, city=None, state=None, **_):
        calls.append((artist, city, state))
        if shows is None:
            value = None if _seed(artist) % 3 else []
        else:
            value = shows.get(artist, [])
        if isinstance(value, str):
            return {"ok": False, "error": value}
        events = sample_events(artist, city, state) if value is None else value
        return {"ok": True, "artist": artist, "matched_by": "performer_id", "events": events, "mock": True}
    events_fn.calls = calls
    return events_fn


def fake_spotify(artist: str) -> Dict:
    """A resolved Spotify result; top tracks are the artist's songs in the catalog."""
    titles = list(dict.fromkeys(s["title"] for s in load_catalog() if s["artist"] == artist))[:3] or ["Hit"]
    sid = _id(artist)
    return {
        "ok": True,
        "artist": {"id": sid, "name": artist, "url": f"https://open.spotify.com/artist/{sid}",
                   "image": None, "exact_match": True},
        "top_tracks": [{"name": t, "artists": [artist], "url": f"https://open.spotify.com/track/{sid}{i}"}
                       for i, t in enumerate(titles)],
        "top_tracks_source": "sample data",
    }


def fake_setlist(artist: str) -> Dict:
    return {"ok": True, "source": "playlist_fallback", "setlist": None, "tracks": [], "unmatched": [],
            "playlists": [{"name": f"This Is {artist}", "owner": "Spotify",
                           "url": f"https://open.spotify.com/playlist/{_id(artist)}", "tracks": 50}],
            "notes": ["sample data"]}


def fake_lookup(spotify_overrides: Optional[Dict[str, Dict]] = None):
    """
    A stand-in for lookup.look_up_artist (Spotify and setlist only; the
    pipeline fetches concerts itself). Artists in `spotify_overrides` get
    that Spotify result instead, e.g. a failed or fuzzy lookup.
    """
    spotify_overrides = spotify_overrides or {}

    def lookup_fn(artist, city=None, state=None, tools=("spotify", "setlist")):
        if "concerts" in tools:
            raise ValueError("fake_lookup only fakes spotify and setlist; the pipeline fetches concerts")
        return {"spotify": spotify_overrides.get(artist) or fake_spotify(artist),
                "setlist": fake_setlist(artist)}
    return lookup_fn
