"""
Tests for the Phase 3 tools. No network: every HTTP call is replaced with a
fake, so these run without API keys and check the logic around the calls
(what gets requested, which fallbacks fire, and how failures are contained).
"""

import time
from datetime import datetime

import pytest
import requests

from src import concerts, config, lookup, setlists, spotify, tool_utils
from src.tool_utils import ToolError, get_json, tool_result


# --- tool_utils ------------------------------------------------------------

class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self.ok = 200 <= status < 300
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


@pytest.mark.parametrize("status, expected", [
    (403, "rejected the API key"),
    (429, "rate limit"),
    (500, "HTTP 500"),
])
def test_get_json_maps_statuses_to_tool_errors(monkeypatch, status, expected):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(status, {}))
    with pytest.raises(ToolError, match=expected) as info:
        get_json("Svc", "https://x")
    assert info.value.status == status


def test_get_json_404_can_mean_no_results(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(404, {}))
    assert get_json("Svc", "https://x", not_found_ok=True) is None


def test_errors_never_leak_the_url_or_key(monkeypatch):
    def boom(url, params=None, **kwargs):
        raise requests.ConnectionError(f"failed: {url}?client_id={params['client_id']}")
    monkeypatch.setattr(requests, "get", boom)
    with pytest.raises(ToolError) as info:
        get_json("Svc", "https://x", params={"client_id": "SECRET123"})
    assert "SECRET123" not in str(info.value)
    assert "ConnectionError" in str(info.value)


def test_timeouts_are_reported_and_passed_to_requests(monkeypatch):
    seen = {}

    def slow(url, timeout=None, **kwargs):
        seen["timeout"] = timeout
        raise requests.Timeout()
    monkeypatch.setattr(requests, "get", slow)
    with pytest.raises(ToolError, match="timed out"):
        get_json("Svc", "https://x")
    assert seen["timeout"] == tool_utils.TIMEOUT


def test_tool_result_contains_every_kind_of_failure():
    @tool_result
    def expected():
        raise ToolError("nope")

    @tool_result
    def unexpected():
        raise KeyError("surprise")

    @tool_result
    def fine():
        return {"x": 1}

    assert expected() == {"ok": False, "error": "nope"}
    assert unexpected()["ok"] is False and "KeyError" in unexpected()["error"]
    assert fine() == {"ok": True, "x": 1}


@pytest.mark.parametrize("value", [None, "", "..."])
def test_missing_or_placeholder_keys_are_caught(value):
    with pytest.raises(ToolError, match="SEATGEEK_API_KEY"):
        tool_utils.require_key("SeatGeek", value, "SEATGEEK_API_KEY")


# --- concerts --------------------------------------------------------------

def _event(title, performers):
    return {"id": 1, "title": title, "datetime_local": "2027-01-01T20:00:00",
            "venue": {"name": "Arena", "city": "LA", "state": "CA"},
            "url": "https://seatgeek/e1", "performers": [{"name": p} for p in performers]}


@pytest.fixture
def seatgeek(monkeypatch):
    """Fake SeatGeek: records requests and answers from `responses`."""
    monkeypatch.setattr(config, "SEATGEEK_CLIENT_ID", "id")
    monkeypatch.setattr(config, "SEATGEEK_CLIENT_SECRET", None)
    monkeypatch.delenv("SEATGEEK_MOCK", raising=False)
    calls, responses = [], {}

    def fake(service, url, params=None, **kwargs):
        calls.append((url.rsplit("/", 1)[-1], params))
        return responses[url.rsplit("/", 1)[-1]]
    monkeypatch.setattr(concerts, "get_json", fake)
    return calls, responses


def test_concerts_prefer_performer_id(seatgeek):
    calls, responses = seatgeek
    responses["performers"] = {"performers": [{"id": 9, "name": "Kendrick Lamar Tribute"},
                                              {"id": 7, "name": "Kendrick Lamar"}]}
    responses["events"] = {"events": [_event("Kendrick Lamar", ["Kendrick Lamar"])]}

    r = concerts.get_events("kendrick lamar", city="Los Angeles")
    events_params = calls[1][1]
    assert r["ok"] and r["matched_by"] == "performer_id"
    assert events_params["performers.id"] == 7 and "q" not in events_params
    assert events_params["venue.city"] == "Los Angeles"
    assert "datetime_utc.gte" in events_params  # past shows excluded
    assert r["events"][0]["url"] == "https://seatgeek/e1"


def test_concerts_fall_back_to_filtered_text_search(seatgeek):
    calls, responses = seatgeek
    responses["performers"] = {"performers": []}
    responses["events"] = {"events": [_event("Some Band", ["Some Band"]),
                                      _event("Kendrick Lamar Tribute Night", ["Tribute Band"]),
                                      _event("Festival", ["Some Band", "Kendrick Lamar"])]}

    r = concerts.get_events("Kendrick Lamar")
    assert r["matched_by"] == "text_search" and calls[1][1]["q"] == "Kendrick Lamar"
    assert [e["title"] for e in r["events"]] == ["Festival"]


def test_performer_names_match_across_accents_and_ampersands(seatgeek):
    calls, responses = seatgeek
    responses["performers"] = {"performers": [{"id": 3, "name": "Tiesto"}]}
    responses["events"] = {"events": []}
    assert concerts.get_events("Tiësto")["matched_by"] == "performer_id"
    assert concerts._norm("Simon & Garfunkel") == concerts._norm("simon and  garfunkel")


def test_concerts_ask_only_for_the_next_year(seatgeek):
    calls, responses = seatgeek
    responses["performers"] = {"performers": []}
    responses["events"] = {"events": []}
    concerts.get_events("Anyone")
    params = calls[-1][1]
    start, end = (datetime.fromisoformat(params[k]) for k in ("datetime_utc.gte", "datetime_utc.lte"))
    assert (end - start).days == 365


def test_concerts_mock_mode_is_labeled_and_offline(monkeypatch):
    monkeypatch.setenv("SEATGEEK_MOCK", "1")
    monkeypatch.setattr(concerts, "get_json", lambda *a, **k: pytest.fail("network used"))
    r = concerts.get_events("Anyone")
    assert r["mock"] is True and r["events"]


# --- spotify ---------------------------------------------------------------

class FakeSpotify:
    def __init__(self, search_results, top_tracks_status=403):
        self.search_results = search_results  # {type: payload}
        self.top_tracks_status = top_tracks_status
        self.top_tracks_calls = 0

    def search(self, q, type, limit, market):
        return self.search_results[type](q) if callable(self.search_results[type]) else self.search_results[type]

    def artist_top_tracks(self, artist_id, country):
        self.top_tracks_calls += 1
        raise spotify.spotipy.SpotifyException(self.top_tracks_status, -1, "Forbidden")


def _track(name, artist_id="A1", artist="Artist"):
    return {"id": name, "name": name, "artists": [{"id": artist_id, "name": artist}],
            "album": {"name": "Album"}, "external_urls": {"spotify": f"https://s/{name}"}, "uri": name}


@pytest.fixture
def fake_spotify(monkeypatch):
    def install(client):
        monkeypatch.setattr(spotify, "get_client", lambda: client)
        monkeypatch.setattr(spotify, "_top_tracks_blocked", False)
        return client
    return install


def test_top_tracks_falls_back_to_search_after_403_and_remembers(fake_spotify):
    client = fake_spotify(FakeSpotify({
        "artist": {"artists": {"items": [{"id": "A1", "name": "Artist", "images": []}]}},
        "track": {"tracks": {"items": [_track("Hit"), _track("Hit"), _track("Other", "B2", "Someone"),
                                       None, _track("Deep Cut")]}},
    }))
    first = spotify.artist_with_top_tracks("artist")
    spotify.artist_with_top_tracks("artist")

    assert first["ok"] and first["top_tracks_source"] == "search"
    assert [t["name"] for t in first["top_tracks"]] == ["Hit", "Deep Cut"]  # deduped, other artist dropped
    assert client.top_tracks_calls == 1  # the 403 isn't retried on the second call
    assert first["artist"]["exact_match"] is True


def test_top_tracks_other_errors_are_not_swallowed(fake_spotify):
    fake_spotify(FakeSpotify({"artist": {"artists": {"items": [{"id": "A1", "name": "Artist"}]}}},
                             top_tracks_status=500))
    r = spotify.artist_with_top_tracks("Artist")
    assert r == {"ok": False, "error": "Spotify returned HTTP 500"}


def test_find_track_loose_query_must_share_the_title(fake_spotify):
    fake_spotify(FakeSpotify({"track": lambda q: {"tracks": {"items": (
        [] if q.startswith("track:") else [_track("Different Song"), _track("Song Title (Live)")])}}}))
    assert spotify.find_track("Song Title", "Artist")["name"] == "Song Title (Live)"


def test_playlist_search_drops_nulls_and_unrelated_playlists(fake_spotify):
    items = [None, {"name": "Deftones setlist"}, {"name": "LoRoom tour setlist"}]
    fake_spotify(FakeSpotify({"playlist": {"playlists": {"items": items}}}))
    assert [p["name"] for p in spotify.search_playlists("x", must_mention="Lo Room")] == ["LoRoom tour setlist"]


# --- setlists --------------------------------------------------------------

def _setlist(date, songs):
    return {"eventDate": date, "url": f"https://setlist/{date}", "venue": {"name": "V", "city": {"name": "C"}},
            "sets": {"set": [{"song": songs}]}}


@pytest.fixture
def fake_setlistfm(monkeypatch):
    monkeypatch.setattr(setlists, "MIN_INTERVAL", 0)
    pages = {}
    monkeypatch.setattr(setlists, "_get", lambda path, **p: pages[path.split("/")[1]])
    return pages


def test_recent_setlist_skips_short_entries_and_tapes(fake_setlistfm):
    fake_setlistfm["search"] = {"artist": [{"name": "Artist & Friend", "mbid": "x"},
                                           {"name": "Artist", "mbid": "m1"}]}
    fake_setlistfm["artist"] = {"setlist": [
        _setlist("18-12-2025", [{"name": "A"}, {"name": "B"}]),           # too short
        _setlist("14-12-2025", [{"name": "Intro", "tape": True}, {"name": ""}]
                 + [{"name": f"S{i}"} for i in range(5)] + [{"name": "Cov", "cover": {"name": "Orig"}}]),
    ]}
    s = setlists.recent_setlist("artist")
    assert s["date"] == "2025-12-14"
    assert [x["name"] for x in s["songs"]] == ["S0", "S1", "S2", "S3", "S4", "Cov"]
    assert s["songs"][-1]["cover_of"] == "Orig"


def test_setlist_links_covers_to_the_original_artist(fake_setlistfm, monkeypatch):
    fake_setlistfm["search"] = {"artist": [{"name": "Artist", "mbid": "m1"}]}
    fake_setlistfm["artist"] = {"setlist": [_setlist("01-01-2026", [{"name": f"S{i}"} for i in range(4)]
                                                    + [{"name": "S0"}, {"name": "Cov", "cover": {"name": "Orig"}}])]}
    asked = []
    monkeypatch.setattr(spotify, "find_track", lambda t, a: asked.append((t, a)) or {"url": t})

    r = setlists.setlist_with_links("Artist")
    assert r["ok"] and r["source"] == "setlist.fm"
    assert ("Cov", "Orig") in asked
    assert len(asked) == 5  # the repeated "S0" is searched once


def test_setlist_falls_back_to_playlists_when_setlistfm_fails(monkeypatch):
    def down(artist):
        raise ToolError("setlist.fm timed out")
    monkeypatch.setattr(setlists, "recent_setlist", down)
    monkeypatch.setattr(spotify, "search_playlists", lambda q, must_mention=None: [{"name": "Artist setlist"}])

    r = setlists.setlist_with_links("Artist")
    assert r["ok"] and r["source"] == "playlist_fallback"
    assert r["notes"] == ["setlist.fm timed out"]


def test_setlist_falls_back_when_too_few_songs_match(monkeypatch):
    monkeypatch.setattr(setlists, "recent_setlist",
                        lambda a: {"songs": [{"name": f"S{i}", "cover_of": None} for i in range(6)]})
    monkeypatch.setattr(spotify, "find_track", lambda t, a: {"url": t} if t == "S0" else None)
    monkeypatch.setattr(spotify, "search_playlists", lambda q, must_mention=None: [])

    r = setlists.setlist_with_links("Artist")
    assert r["source"] == "playlist_fallback" and len(r["tracks"]) == 1
    assert any("only 1" in n for n in r["notes"])


def test_setlist_reports_both_failures_when_everything_is_down(monkeypatch):
    def down(*a, **k):
        raise ToolError("down")
    monkeypatch.setattr(setlists, "recent_setlist", down)
    monkeypatch.setattr(spotify, "search_playlists", down)
    r = setlists.setlist_with_links("Artist")
    assert r["ok"] is False and "playlist fallback failed" in r["error"]


def test_setlistfm_retries_once_on_429(monkeypatch):
    monkeypatch.setattr(setlists, "MIN_INTERVAL", 0)
    monkeypatch.setattr(setlists, "RETRY_AFTER_429", 0)
    monkeypatch.setattr(config, "SETLISTFM_API_KEY", "k")
    answers = [ToolError("limited", 429), {"artist": []}]

    def fake(*a, **k):
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(setlists, "get_json", fake)
    assert setlists._get("/search/artists") == {"artist": []}


# --- lookup ----------------------------------------------------------------

def test_one_failing_or_hanging_tool_does_not_break_the_rest(monkeypatch):
    monkeypatch.setattr(spotify, "artist_with_top_tracks", lambda a: {"ok": True, "artist": a})
    monkeypatch.setattr(concerts, "get_events", lambda a, **k: time.sleep(2) or {"ok": True})
    monkeypatch.setattr(setlists, "setlist_with_links", lambda a: (_ for _ in ()).throw(RuntimeError()))

    start = time.monotonic()
    r = lookup.look_up_artist("Artist", deadline=0.5)
    assert time.monotonic() - start < 1.5
    assert r["spotify"] == {"ok": True, "artist": "Artist"}
    assert r["concerts"]["ok"] is False and "longer than" in r["concerts"]["error"]
    assert r["setlist"]["ok"] is False and "RuntimeError" in r["setlist"]["error"]
