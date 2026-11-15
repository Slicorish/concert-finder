"""
Spotify tool (Phase 3): artist search, top tracks, track and playlist search.

Uses the client-credentials flow, which needs no user login: the app's own
SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET are exchanged for a token, and
spotipy refreshes it when it expires.

Limits found while building this (development-mode app, checked 2026-11-15):
- GET /artists/{id}/top-tracks returns 403. top_tracks() tries it once, then
  falls back to a track search for `artist:"<name>"` filtered to that artist's
  ID. Search returns results roughly by popularity, so this is a close stand-in.
- Search accepts limit <= 10, so limits are clamped.
- Artist objects from search have no genres, followers or popularity.
- Playlist search can return null entries, which are skipped.
"""

import functools
import logging
from typing import Callable, Dict, List, Optional

import requests
import spotipy
from spotipy.cache_handler import MemoryCacheHandler
from spotipy.oauth2 import SpotifyClientCredentials, SpotifyOauthError

from src import config
from src.tool_utils import TIMEOUT, ToolError, require_key, tool_result

SERVICE = "Spotify"
MARKET = "US"
MAX_SEARCH_LIMIT = 10

# spotipy logs every HTTP error itself; _call() already reports them, and the
# expected top-tracks 403 would otherwise print on every run.
logging.getLogger("spotipy.client").setLevel(logging.CRITICAL)

# Set after the first 403 from top-tracks so later calls skip straight to search.
_top_tracks_blocked = False


@functools.lru_cache(maxsize=1)
def get_client() -> spotipy.Spotify:
    """Builds one shared Spotify client using client-credentials auth."""
    auth = SpotifyClientCredentials(
        client_id=require_key(SERVICE, config.SPOTIFY_CLIENT_ID, "SPOTIFY_CLIENT_ID"),
        client_secret=require_key(SERVICE, config.SPOTIFY_CLIENT_SECRET, "SPOTIFY_CLIENT_SECRET"),
        cache_handler=MemoryCacheHandler(),  # keep the token in memory, no .cache file
        requests_timeout=TIMEOUT,
    )
    # status_retries=0: spotipy otherwise sleeps through 429 Retry-After headers,
    # which can be minutes long. A quick error beats a frozen app.
    return spotipy.Spotify(auth_manager=auth, requests_timeout=TIMEOUT, retries=1, status_retries=0)


def _call(fn: Callable, *args, **kwargs):
    """Runs a spotipy call and turns its errors into ToolError."""
    try:
        return fn(*args, **kwargs)
    except spotipy.SpotifyException as e:
        if e.http_status == 429:
            raise ToolError("Spotify rate limit reached (HTTP 429); try again shortly", 429) from None
        raise ToolError(f"Spotify returned HTTP {e.http_status}", e.http_status) from None
    except SpotifyOauthError:
        raise ToolError("Spotify rejected the client ID/secret; check .env") from None
    except requests.Timeout:
        raise ToolError("Spotify timed out") from None
    except requests.RequestException as e:
        raise ToolError(f"Spotify could not be reached ({type(e).__name__})") from None


def _same_name(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


def _quote(text: str) -> str:
    # Field filters use double quotes, so drop any inside the value.
    return text.replace('"', "")


def _artist_summary(a: Dict) -> Dict:
    images = a.get("images") or []
    return {
        "id": a["id"],
        "name": a["name"],
        "url": a.get("external_urls", {}).get("spotify"),
        "image": images[0]["url"] if images else None,
    }


def _track_summary(t: Dict) -> Dict:
    return {
        "id": t["id"],
        "name": t["name"],
        "artists": [a["name"] for a in t.get("artists", [])],
        "album": (t.get("album") or {}).get("name"),
        "url": t.get("external_urls", {}).get("spotify"),
        "uri": t.get("uri"),
    }


# --- Plain functions (raise ToolError). Other tools build on these. ---

def find_artist(name: str) -> Optional[Dict]:
    """Returns the best artist match for a name, preferring an exact name match."""
    res = _call(get_client().search, q=name, type="artist", limit=5, market=MARKET)
    items = [a for a in res.get("artists", {}).get("items", []) if a]
    if not items:
        return None
    exact = next((a for a in items if _same_name(a["name"], name)), None)
    # exact_match=False means Spotify's closest guess ("LoRoom" -> "Lo Room"),
    # which callers should show as "did you mean".
    return {**_artist_summary(exact or items[0]), "exact_match": exact is not None}


def find_track(title: str, artist: str) -> Optional[Dict]:
    """
    Finds one track by title and artist. Tries a strict field search first,
    then a loose one, and only accepts results credited to that artist.
    """
    wanted = title.strip().casefold()
    queries = [
        (f'track:"{_quote(title)}" artist:"{_quote(artist)}"', False),
        # The loose query can return any song by the artist, so it also has to
        # share the title ("30 For 30" vs "30 for 30 (with SZA)" both pass).
        (f"{title} {artist}", True),
    ]
    for q, check_title in queries:
        res = _call(get_client().search, q=q, type="track", limit=5, market=MARKET)
        for t in res.get("tracks", {}).get("items", []):
            if not t or not any(_same_name(a["name"], artist) for a in t.get("artists", [])):
                continue
            name = t["name"].casefold()
            if not check_title or wanted in name or name in wanted:
                return _track_summary(t)
    return None


def _compact(text: str) -> str:
    """Lowercase letters and digits only, so "Lo Room" and "LoRoom" compare equal."""
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def search_playlists(query: str, limit: int = 3, must_mention: Optional[str] = None) -> List[Dict]:
    """
    Searches public playlists. Null entries (deleted playlists) are skipped.

    Spotify fills weak searches with unrelated playlists, so with must_mention
    only playlists whose name contains that text are kept.
    """
    limit = max(1, min(limit, MAX_SEARCH_LIMIT))
    fetch = MAX_SEARCH_LIMIT if must_mention else limit  # fetch extra to survive filtering
    res = _call(get_client().search, q=query, type="playlist", limit=fetch, market=MARKET)
    playlists = [
        {
            "name": p["name"],
            "owner": (p.get("owner") or {}).get("display_name"),
            "url": p.get("external_urls", {}).get("spotify"),
            "tracks": (p.get("tracks") or {}).get("total"),
        }
        for p in res.get("playlists", {}).get("items", [])
        if p
    ]
    if must_mention:
        playlists = [p for p in playlists if _compact(must_mention) in _compact(p["name"] or "")]
    return playlists[:limit]


def _top_tracks_for(artist: Dict, limit: int) -> List[Dict]:
    global _top_tracks_blocked
    if not _top_tracks_blocked:
        try:
            res = _call(get_client().artist_top_tracks, artist["id"], country=MARKET)
            return [_track_summary(t) for t in res.get("tracks", [])[:limit]]
        except ToolError as e:
            if e.status != 403:
                raise
            _top_tracks_blocked = True

    res = _call(get_client().search, q=f'artist:"{_quote(artist["name"])}"', type="track",
                limit=MAX_SEARCH_LIMIT, market=MARKET)
    tracks, seen = [], set()
    for t in res.get("tracks", {}).get("items", []):
        if not t or artist["id"] not in {a["id"] for a in t.get("artists", [])}:
            continue
        key = t["name"].casefold()
        if key not in seen:  # the same song often appears on an album and a single
            seen.add(key)
            tracks.append(_track_summary(t))
    return tracks[:limit]


# --- Tools (never raise; return {"ok": ...}). ---

@tool_result
def artist_with_top_tracks(name: str, limit: int = 5) -> Dict:
    """Looks up an artist on Spotify and returns their profile link and top tracks."""
    artist = find_artist(name)
    if artist is None:
        raise ToolError(f"No Spotify artist found for '{name}'")
    limit = max(1, min(limit, MAX_SEARCH_LIMIT))
    return {
        "artist": artist,
        "top_tracks": _top_tracks_for(artist, limit),
        "top_tracks_source": "search" if _top_tracks_blocked else "top-tracks endpoint",
    }


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(artist_with_top_tracks(" ".join(sys.argv[1:]) or "Kendrick Lamar"), indent=2))
