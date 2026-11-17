"""
Tests for Phase 4: the pipeline's fallback to the next artist, the alert
store, the agent's function-calling loop and trace, and the CLI report.
No network: every tool and the Gemini client are fakes.
"""

from types import SimpleNamespace

import pytest
from google.genai import types

from src import agent, alerts, fakes, main, pipeline
from src.artists import rank_artists
from src.profiles import PROFILES

PROFILE = "hip_hop_head"


@pytest.fixture(scope="module")
def songs():
    return main.load_songs(str(main.SONGS_CSV))


@pytest.fixture(scope="module")
def ranking(songs):
    return [p.artist for p in rank_artists(PROFILES[PROFILE], songs)][:10]


def event(eid, when="2027-01-10T20:00:00", city="Los Angeles"):
    return {"id": eid, "title": "Show", "datetime_local": when, "date_tbd": False, "venue": "Arena",
            "city": city, "state": "CA", "country": "US", "url": f"https://seatgeek.com/e/{eid}",
            "performers": []}


fake_events = fakes.fake_events     # dict of artist -> events list, or an error string
fake_lookup = fakes.fake_lookup()   # every artist resolves on Spotify


# --- pipeline ----------------------------------------------------------------

def test_pipeline_falls_back_to_next_artists(songs, ranking):
    # #1 has no shows, #2's lookup fails, #3 and #5 have shows, #4 has none.
    shows = {ranking[1]: "SeatGeek timed out", ranking[2]: [event(1)], ranking[4]: [event(2)],
             ranking[5]: [event(3)]}
    ev = fake_events(shows)
    res = pipeline.run_pipeline(PROFILE, PROFILES[PROFILE], songs, "Los Angeles", want=2,
                                events_fn=ev, lookup_fn=fake_lookup)
    assert [r.pick.artist for r in res.reports] == [ranking[2], ranking[4]]
    assert [r.rank for r in res.reports] == [3, 5]
    assert [s.artist for s in res.skipped] == [ranking[0], ranking[1], ranking[3]]
    assert "near Los Angeles" in res.skipped[0].reason
    assert "timed out" in res.skipped[1].reason
    assert len(ev.calls) == 5  # stops as soon as `want` artists are found
    assert all(c[1] == "Los Angeles" for c in ev.calls)
    assert not res.no_shows_found
    assert ranking[1] not in res.events_by_artist  # failed lookups aren't treated as "no shows"


def test_pipeline_with_no_shows_returns_top_artists(songs, ranking):
    res = pipeline.run_pipeline(PROFILE, PROFILES[PROFILE], songs, want=3, max_candidates=6,
                                events_fn=fake_events({}), lookup_fn=fake_lookup)
    assert res.no_shows_found
    assert [r.pick.artist for r in res.reports] == ranking[:3]
    assert [s.artist for s in res.skipped] == ranking[3:6]
    text = main.format_report(res)
    assert "No upcoming shows anywhere" in text and ranking[0] in text


def test_report_shows_tickets_and_setlist(songs, ranking):
    res = pipeline.run_pipeline(PROFILE, PROFILES[PROFILE], songs, want=1,
                                events_fn=fake_events({ranking[0]: [event(7)]}), lookup_fn=fake_lookup)
    text = main.format_report(res)
    assert "Tickets / resale (SeatGeek): https://seatgeek.com/e/7" in text
    assert "https://open.spotify.com/artist/" in text and "This Is" in text


# --- alerts ------------------------------------------------------------------

def test_alerts_only_report_new_events(tmp_path):
    store = alerts.AlertStore(tmp_path / "seen.json")
    first = alerts.new_events("p", {"A": [event(1), event(2)]}, store)
    assert first.first_check and len(first.alerts) == 2

    again = alerts.new_events("p", {"A": [event(1), event(2)]}, alerts.AlertStore(tmp_path / "seen.json"))
    assert again.alerts == [] and not again.first_check

    later = alerts.new_events("p", {"A": [event(1), event(2), event(3)], "B": [event(1)]}, store)
    # event 3 is new for A; event 1 is new for B (keys are per artist)
    assert sorted(a.key for a in later.alerts) == ["a::3", "b::1"]


def test_alert_profiles_are_separate_and_mark_seen_optional(tmp_path):
    store = alerts.AlertStore(tmp_path / "seen.json")
    alerts.new_events("p1", {"A": [event(1)]}, store)
    assert len(alerts.new_events("p2", {"A": [event(1)]}, store, mark_seen=False).alerts) == 1
    assert len(alerts.new_events("p2", {"A": [event(1)]}, store).alerts) == 1


def test_corrupt_alert_file_is_treated_as_empty(tmp_path):
    path = tmp_path / "seen.json"
    path.write_text("{not json")
    assert len(alerts.new_events("p", {"A": [event(1)]}, alerts.AlertStore(path)).alerts) == 1


def test_check_alerts_runs_events_for_top_artists(tmp_path, songs, ranking):
    ev = fake_events({ranking[0]: [event(9)], ranking[1]: "SeatGeek rate limit reached"})
    report = alerts.check_alerts(PROFILE, PROFILES[PROFILE], songs, city="LA", top_n=3,
                                 store=alerts.AlertStore(tmp_path / "s.json"), events_fn=ev)
    assert [c[0] for c in ev.calls] == ranking[:3]
    assert [a.artist for a in report.alerts] == [ranking[0]]
    assert ranking[1] in report.errors
    assert any("couldn't check" in line for line in alerts.format_alerts(report))


# --- agent -------------------------------------------------------------------

def model_turn(*parts):
    return SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model", parts=list(parts)))])


def call(name, **args):
    return types.Part(function_call=types.FunctionCall(id=f"id-{name}", name=name, args=args))


class FakeGemini:
    """Plays back scripted model turns and records what it was sent."""

    def __init__(self, turns):
        self.vertexai = False
        self.turns = list(turns)
        self.requests = []
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, model, contents, config):
        self.requests.append(list(contents))
        return self.turns.pop(0)


def test_agent_loop_runs_tools_and_writes_trace(tmp_path, monkeypatch):
    monkeypatch.setattr(agent.concerts, "get_events", lambda artist, city=None, state=None: {
        "ok": True, "artist": artist, "matched_by": "performer_id", "mock": False,
        "events": [event(5)] if artist == "B" else []})
    fake = FakeGemini([
        model_turn(types.Part(text="Rank artists first.", thought=True),
                   call("recommend_artists_for_profile", profile=PROFILE, count=2)),
        model_turn(types.Part(text="Checking shows for A and B."),
                   call("find_concerts", artist="A", city="Los Angeles"),
                   call("find_concerts", artist="B", city="Los Angeles")),
        model_turn(call("no_such_tool")),
        model_turn(types.Part(text="B plays Arena: https://seatgeek.com/e/5")),
    ])
    trace = tmp_path / "traces.md"
    run = agent.run_agent(PROFILE, "Los Angeles", client=fake, trace_path=trace)

    assert run.error is None and run.stop_reason == "final answer"
    assert run.final == "B plays Arena: https://seatgeek.com/e/5"
    assert run.tool_calls == 4
    first_result = run.steps[0].calls[0]["result"]
    assert first_result["ok"] and len(first_result["artists"]) == 2
    assert run.steps[2].calls[0]["result"]["ok"] is False

    # Each tool result goes back to the model, matched to its call ID.
    sent = fake.requests[2][-1].parts
    assert [p.function_response.id for p in sent] == ["id-find_concerts"] * 2
    assert sent[1].function_response.response["result"]["events"][0]["url"].endswith("/5")

    text = trace.read_text()
    assert text.startswith("# Agent traces")
    for expected in ("Reasoning (thought summary):", "> Rank artists first.", "> Checking shows for A and B.",
                     '`find_concerts(artist="A", city="Los Angeles")`', "Unknown tool", "### Final answer"):
        assert expected in text


def test_agent_stops_after_max_steps_and_logs_errors(tmp_path):
    loop = FakeGemini([model_turn(call("recommend_artists_for_profile", profile=PROFILE))] * 3)
    run = agent.run_agent(PROFILE, client=loop, max_steps=3, trace_path=tmp_path / "t.md")
    assert "stopped after 3" in run.stop_reason and run.tool_calls == 3

    class Broken(FakeGemini):
        def _generate(self, **kwargs):
            raise RuntimeError("quota exceeded")
    broken = Broken([])
    broken.models = SimpleNamespace(generate_content=broken._generate)
    run = agent.run_agent(PROFILE, client=broken, trace_path=tmp_path / "t.md")
    assert run.stop_reason == "error" and "quota exceeded" in run.error
    assert (tmp_path / "t.md").read_text().count("## Run ") == 2


def test_agent_falls_back_when_model_overloaded(tmp_path, monkeypatch):
    # Fixed names, so a GEMINI_MODEL override in .env doesn't change the test.
    monkeypatch.setattr(agent.config, "GEMINI_FALLBACK_MODEL", "fallback-model")
    class Overloaded(Exception):
        code = 503

    class Busy(FakeGemini):
        def _generate(self, model, contents, config):
            self.requests.append(model)
            if model == "main-model":
                raise Overloaded("This model is currently experiencing high demand")
            return self.turns.pop(0)
    busy = Busy([model_turn(types.Part(text="done"))])
    busy.models = SimpleNamespace(generate_content=busy._generate)
    run = agent.run_agent(PROFILE, client=busy, model="main-model", trace_path=tmp_path / "t.md")
    assert run.final == "done" and run.model == "fallback-model"
    assert busy.requests == ["main-model", "fallback-model"]
    assert "Fallback:" in (tmp_path / "t.md").read_text()


def test_agent_tools_validate_input():
    assert not agent.call_tool("recommend_artists_for_profile", {"profile": "nope"})["ok"]
    assert not agent.call_tool("find_concerts", {"wrong_arg": 1})["ok"]
    page2 = agent.recommend_artists_for_profile(PROFILE, start=5, count=5)
    assert [a["rank"] for a in page2["artists"]] == [6, 7, 8, 9, 10] and page2["has_more"]


def test_tool_declarations_have_typed_params():
    fake = FakeGemini([])
    decls = agent._generation_config(fake).tools[0].function_declarations
    by_name = {d.name: d for d in decls}
    assert set(by_name) == set(agent.TOOLS)
    schema = by_name["find_concerts"].parameters_json_schema
    assert schema["required"] == ["artist"]
    assert "city" in schema["properties"]
    assert "Args:" in by_name["find_concerts"].description


# --- CLI ---------------------------------------------------------------------

def test_cli_parses_profile_city_and_modes():
    a = main.parse_args(["pop_happy", "Los Angeles", "--state", "CA"])
    assert (a.profile, a.city, a.state, a.agent) == ("pop_happy", "Los Angeles", "CA", False)
    assert main.parse_args(["metalhead", "--agent"]).agent
    with pytest.raises(SystemExit):
        main.parse_args(["not_a_profile"])


def test_check_alerts_reuses_prefetched_events(tmp_path, songs, ranking):
    ev = fake_events({ranking[4]: [event(11)]})
    prefetched = {ranking[0]: [event(10)], ranking[1]: [], ranking[2]: []}
    report = alerts.check_alerts(PROFILE, PROFILES[PROFILE], songs, top_n=5, events_fn=ev,
                                 store=alerts.AlertStore(tmp_path / "s.json"), prefetched=prefetched)
    assert [c[0] for c in ev.calls] == [ranking[3], ranking[4]]  # only the ones not prefetched
    assert sorted(a.artist for a in report.alerts) == sorted([ranking[0], ranking[4]])
