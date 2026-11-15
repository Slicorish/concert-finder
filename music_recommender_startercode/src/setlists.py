"""
Setlist tool (Phase 3): an artist's most recent setlist, linked to Spotify.

1. setlist.fm: find the artist's MusicBrainz ID (MBID), preferring an exact
   name match, then load their setlists (newest first) and take the first one
   with at least MIN_SONGS real songs. That skips announced shows with no songs
   yet and partial entries. Intro tapes are dropped.
2. Spotify: match each song to a track. Covers are searched under the
   original artist, since that's the recording a listener would want.
3. Fallback: if there's no usable setlist, setlist.fm fails, or fewer than
   MIN_MATCHES songs match, search Spotify playlists for "<artist> setlist".

setlist.fm allows about 2 requests per second but rejected 0.6s spacing in
practice, so calls are 1s apart and a 429 gets one retry.
"""

import threading
import time
from datetime import datetime
from typing import Dict, List, Optional

from src import config, spotify
from src.tool_utils import ToolError, get_json, require_key, tool_result

SERVICE = "setlist.fm"
BASE_URL = "https://api.setlist.fm/rest/1.0"
MIN_SONGS = 5      # a setlist shorter than this is probably incomplete
MIN_MATCHES = 3    # fewer Spotify matches than this triggers the playlist fallback
MIN_INTERVAL = 1.0  # seconds between setlist.fm requests
RETRY_AFTER_429 = 2.0  # one retry after this many seconds if still rate limited

_last_call = 0.0
_lock = threading.Lock()


def _throttle() -> None:
    global _last_call
    with _lock:
        wait = MIN_INTERVAL - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()


def _get(path: str, **params) -> Optional[Dict]:
    headers = {
        "x-api-key": require_key(SERVICE, config.SETLISTFM_API_KEY, "SETLISTFM_API_KEY"),
        "Accept": "application/json",
    }
    for attempt in range(2):
        _throttle()
        try:
            # setlist.fm answers 404 when a search has no results.
            return get_json(SERVICE, f"{BASE_URL}{path}", params=params, headers=headers, not_found_ok=True)
        except ToolError as e:
            if e.status != 429 or attempt == 1:
                raise
            time.sleep(RETRY_AFTER_429)


def find_artist_mbid(artist: str) -> Optional[str]:
    data = _get("/search/artists", artistName=artist, sort="relevance") or {}
    candidates = data.get("artist", [])
    exact = next((a for a in candidates if a["name"].casefold() == artist.casefold()), None)
    chosen = exact or (candidates[0] if candidates else None)
    return chosen["mbid"] if chosen else None


def _songs(setlist: Dict) -> List[Dict]:
    songs = []
    for section in (setlist.get("sets") or {}).get("set", []):
        for s in section.get("song", []):
            name = (s.get("name") or "").strip()
            if name and not s.get("tape"):
                songs.append({"name": name, "cover_of": (s.get("cover") or {}).get("name")})
    return songs


def _iso_date(dd_mm_yyyy: str) -> str:
    try:
        return datetime.strptime(dd_mm_yyyy, "%d-%m-%Y").date().isoformat()
    except (TypeError, ValueError):
        return dd_mm_yyyy


def recent_setlist(artist: str) -> Optional[Dict]:
    """The artist's newest setlist with at least MIN_SONGS songs, or None."""
    mbid = find_artist_mbid(artist)
    if not mbid:
        return None
    data = _get(f"/artist/{mbid}/setlists", p=1) or {}
    for s in data.get("setlist", []):
        songs = _songs(s)
        if len(songs) >= MIN_SONGS:
            venue = s.get("venue") or {}
            city = venue.get("city") or {}
            return {
                "date": _iso_date(s.get("eventDate")),
                "venue": venue.get("name"),
                "city": city.get("name"),
                "country": (city.get("country") or {}).get("name"),
                "tour": (s.get("tour") or {}).get("name"),
                "url": s.get("url"),
                "songs": songs,
            }
    return None


def _match_songs(artist: str, songs: List[Dict], max_songs: int):
    """Returns (tracks, unmatched, error). Stops at the first Spotify error."""
    tracks, unmatched, seen = [], [], set()
    for song in songs:
        if len(seen) >= max_songs:
            break
        if song["name"].casefold() in seen:  # reprises and encores repeat songs
            continue
        seen.add(song["name"].casefold())
        try:
            match = spotify.find_track(song["name"], song["cover_of"] or artist)
        except ToolError as e:
            return tracks, unmatched, str(e)
        if match:
            tracks.append({"song": song["name"], "cover_of": song["cover_of"], "spotify": match})
        else:
            unmatched.append(song["name"])
    return tracks, unmatched, None


@tool_result
def setlist_with_links(artist: str, max_songs: int = 15) -> Dict:
    """
    The artist's most recent setlist with Spotify links for each song, or Spotify
    playlists as a fallback. "source" says which one you got, and "notes"
    explains why a fallback happened.
    """
    notes = []
    setlist, tracks, unmatched = None, [], []
    try:
        setlist = recent_setlist(artist)
    except ToolError as e:
        notes.append(str(e))

    if setlist:
        tracks, unmatched, err = _match_songs(artist, setlist["songs"], max_songs)
        if err:
            notes.append(err)
        if len(tracks) >= MIN_MATCHES:
            return {"artist": artist, "source": "setlist.fm", "setlist": setlist,
                    "tracks": tracks, "unmatched": unmatched, "playlists": [], "notes": notes}
        notes.append(f"only {len(tracks)} setlist songs matched on Spotify")
    elif not notes:
        notes.append(f"no recent setlist with at least {MIN_SONGS} songs on setlist.fm")

    try:
        playlists = spotify.search_playlists(f"{artist} setlist", must_mention=artist)
    except ToolError as e:
        raise ToolError("; ".join(notes + [f"playlist fallback failed: {e}"])) from None
    if not playlists:
        notes.append("no Spotify playlists named after this artist either")
    return {"artist": artist, "source": "playlist_fallback", "setlist": setlist,
            "tracks": tracks, "unmatched": unmatched, "playlists": playlists, "notes": notes}


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(setlist_with_links(" ".join(sys.argv[1:]) or "Kendrick Lamar"), indent=2))
