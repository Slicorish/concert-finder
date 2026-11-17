"""
Tests for Phase 5: profile validation, the Spotify output guardrail, and the
offline evaluation. No network.
"""

import pytest

from src import evaluate, fakes, main, pipeline
from src.guardrails import ProfileError, check_spotify, validate_profile
from src.profiles import PROFILES

BASE = PROFILES["pop_happy"]


@pytest.fixture(scope="module")
def songs():
    return main.load_songs(str(main.SONGS_CSV))


@pytest.fixture(scope="module")
def ranking(songs):
    return [p.artist for p in pipeline.rank_artists(BASE, songs)][:10]


# --- input guardrail ---------------------------------------------------------

@pytest.mark.parametrize("name", list(PROFILES))
def test_every_predefined_profile_is_valid(name, songs):
    assert validate_profile(PROFILES[name], songs, name=name) is PROFILES[name]


def test_numeric_keys_are_optional(songs):
    validate_profile({"genre": "pop", "mood": "happy"}, songs)


@pytest.mark.parametrize("prefs, expected", [
    ({**BASE, "genre": "hiphop"}, "Did you mean 'hip hop'"),
    ({**BASE, "mood": "angry"}, "Known moods:"),
    ({**BASE, "genre": ""}, "non-empty string"),
    ({**BASE, "genre": 5}, "non-empty string"),
    ({**BASE, "energy": 1.5}, "out of range [0, 1]"),
    ({**BASE, "valence": -0.1}, "out of range"),
    ({**BASE, "tempo_bpm": 0.8}, "out of range [40, 220]"),
    ({**BASE, "duration_sec": 3.5}, "out of range [30, 1800]"),
    ({**BASE, "popularity": 0.85}, "Did you mean 85?"),
    ({**BASE, "energy": "high"}, "must be a number"),
    ({**BASE, "energy": True}, "must be a number"),
    ({**BASE, "energy": float("nan")}, "finite"),
    ({k: v for k, v in BASE.items() if k != "genre"}, "missing required key 'genre'"),
    ({**BASE, "enrgy": 0.8}, "Did you mean 'energy'"),
])
def test_bad_profiles_are_rejected_with_a_clear_message(prefs, expected, songs):
    with pytest.raises(ProfileError) as e:
        validate_profile(prefs, songs, name="custom")
    assert expected in str(e.value)
    assert str(e.value).startswith("Invalid profile 'custom':")


def test_every_problem_is_reported_at_once(songs):
    with pytest.raises(ProfileError) as e:
        validate_profile({"genre": "polka", "energy": 9, "foo": 1}, songs)
    assert len(e.value.problems) == 4  # missing mood, unknown key, unknown genre, energy range


def test_non_dict_is_rejected(songs):
    with pytest.raises(ProfileError, match="expected a dict"):
        validate_profile(["pop"], songs)


def test_pipeline_rejects_bad_profile_before_any_api_call(songs):
    def boom(*a, **k):
        raise AssertionError("API called")
    with pytest.raises(ProfileError):
        pipeline.run_pipeline("x", {**BASE, "mood": "angry"}, songs, events_fn=boom, lookup_fn=boom)


def test_cli_exits_cleanly_on_invalid_profile(monkeypatch, capsys):
    monkeypatch.setitem(main.PROFILES, "pop_happy", {**BASE, "energy": 2})
    with pytest.raises(SystemExit) as e:
        main.main(["pop_happy", "--artists"])
    assert e.value.code == 2
    assert "'energy' = 2 is out of range" in capsys.readouterr().err


# --- output guardrail --------------------------------------------------------

def sp(name, exact=True, url="https://open.spotify.com/artist/abc"):
    return {"ok": True, "artist": {"name": name, "url": url, "exact_match": exact}, "top_tracks": []}


@pytest.mark.parametrize("result, expected", [
    (sp("A"), None),
    ({"ok": False, "error": "No Spotify artist found for 'A'"}, "No Spotify artist found"),
    (sp("A Tribute", exact=False), "closest match was 'A Tribute'"),
    (sp("A", url="https://example.com/a"), "no valid artist link"),
    (sp("A", url=None), "no valid artist link"),
])
def test_check_spotify(result, expected):
    reason = check_spotify("A", result)
    assert reason is None if expected is None else expected in reason


def test_unverified_artist_is_dropped_and_backfilled(songs, ranking):
    lookup = fakes.fake_lookup({ranking[1]: {"ok": False, "error": "No Spotify artist found"}})
    res = pipeline.run_pipeline("pop_happy", BASE, songs, want=3,
                                events_fn=fakes.fake_events(ranking[:5]), lookup_fn=lookup)
    assert [r.pick.artist for r in res.reports] == [ranking[0], ranking[2], ranking[3]]
    assert [(s.artist, "not verified on Spotify" in s.reason) for s in res.skipped] == [(ranking[1], True)]
    assert not res.no_shows_found


def test_no_shows_fallback_only_shows_verified_artists(songs, ranking):
    lookup = fakes.fake_lookup({ranking[0]: sp(ranking[0], exact=False)})
    res = pipeline.run_pipeline("pop_happy", BASE, songs, want=2, max_candidates=5,
                                events_fn=fakes.fake_events([]), lookup_fn=lookup)
    assert res.no_shows_found
    assert [r.pick.artist for r in res.reports] == ranking[1:3]
    first = res.skipped[0]
    assert first.artist == ranking[0] and "no upcoming shows" in first.reason and "closest match" in first.reason


def test_nothing_shown_when_spotify_is_down(songs, ranking):
    down = {"ok": False, "error": "Spotify timed out"}
    lookup = fakes.fake_lookup({a: down for a in ranking})
    res = pipeline.run_pipeline("pop_happy", BASE, songs, want=3, max_candidates=6,
                                events_fn=fakes.fake_events(ranking), lookup_fn=lookup)
    assert res.reports == [] and len(res.skipped) == 6
    assert "could be verified on Spotify" in main.format_report(res)


# --- evaluation --------------------------------------------------------------

def test_offline_evaluation_passes(capsys):
    assert evaluate.main(["--offline"]) == 0
    out = capsys.readouterr().out
    assert "FAIL" not in out
    for check in ("artists found", "events returned", "links valid", "spotify verified"):
        assert check in out


# --- run_report / demo mode ----------------------------------------------------

def test_run_report_demo_needs_no_network_and_records_nothing(monkeypatch):
    from src import alerts, concerts, lookup
    def boom(*a, **k):
        raise AssertionError("real API called in demo mode")
    monkeypatch.setattr(concerts, "get_events", boom)
    monkeypatch.setattr(lookup, "look_up_artist", boom)
    monkeypatch.setattr(alerts.AlertStore, "mark_seen", boom)  # demo must not record alerts

    report = pipeline.run_report("metalhead", "Denver", "CO", demo=True)
    assert report.demo and len(report.result.reports) == 3
    assert all(r.concerts["mock"] for r in report.result.reports if r.events)
    assert all(e["city"] == "Denver" for r in report.result.reports for e in r.events)
    assert report.alerts is not None
    assert pipeline.run_report("metalhead", demo=True, check_new_shows=False).alerts is None


def test_run_report_rejects_invalid_profile(monkeypatch):
    monkeypatch.setitem(PROFILES, "metalhead", {**PROFILES["metalhead"], "mood": "angry"})
    with pytest.raises(ProfileError):
        pipeline.run_report("metalhead", demo=True)


def test_cli_demo_flag(capsys):
    main.main(["metalhead", "--demo", "--no-alerts"])
    out = capsys.readouterr().out
    assert "sample data, no API calls" in out and "SAMPLE DATA" in out


# --- ZIP code search -----------------------------------------------------------

def test_postal_code_validation():
    from src.guardrails import validate_postal_code
    assert validate_postal_code(" 90012 ") == "90012"
    assert validate_postal_code("m5v 3l9") == "M5V 3L9"
    for bad in ("LA", "9001", "900123", ""):
        with pytest.raises(ValueError, match="isn't a ZIP code"):
            validate_postal_code(bad)
    with pytest.raises(ValueError, match="radius"):
        validate_postal_code("90012", 0)


def test_run_report_searches_by_zip(monkeypatch):
    from src import concerts, pipeline
    calls = []

    def fake_get_events(artist, city=None, state=None, postal_code=None, range_mi=50):
        calls.append((city, state, postal_code, range_mi))
        return {"ok": True, "events": []}
    monkeypatch.setattr(concerts, "get_events", fake_get_events)
    offline = lambda *a, **k: {"spotify": {"ok": False, "error": "offline"},
                                "setlist": {"ok": False, "error": "offline"}}
    real_run = pipeline.run_pipeline
    monkeypatch.setattr(pipeline, "run_pipeline", lambda *a, **k: real_run(*a, lookup_fn=offline, **k))
    report = pipeline.run_report("pop_happy", "Los Angeles", "CA", check_new_shows=False,
                                 postal_code="90012", range_mi=30)
    assert calls and all(c == (None, None, "90012", 30) for c in calls)
    assert report.result.location == "within 30 mi of 90012"
    assert "no upcoming shows within 30 mi of 90012" in report.result.skipped[0].reason
