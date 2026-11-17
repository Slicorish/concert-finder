"""
Gemini agent (Phase 4): the same job as src/pipeline.py, but the model
decides which tools to call and in what order.

Tools are plain Python functions with typed signatures and Google-style
docstrings. The SDK turns each one into a FunctionDeclaration (JSON schema
from the type hints, description from the docstring). Automatic function
calling is turned off and the loop in run_agent() runs the calls itself, so
every call, argument, result and piece of reasoning can be logged.

Each run is appended to logs/agent_traces.md: the prompt, the model's thought
summaries and text between calls, every tool call with its arguments, a
trimmed copy of each result, and the final answer.

    python3 -m src.agent hip_hop_head --city "Los Angeles"
"""

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from src import concerts, config, setlists, spotify
from src.artists import rank_artists
from src.guardrails import ProfileError, validate_profile
from src.profiles import PROFILES, describe
from src.recommender import load_catalog

ROOT = Path(__file__).resolve().parent.parent
TRACE_PATH = ROOT / "logs" / "agent_traces.md"
MAX_STEPS = 15          # model turns per run; each turn may call several tools
WANT = 3                # artists with shows the agent should aim for
MAX_CANDIDATES = 10     # how far down the ranking it may look
TRACE_RESULT_CHARS = 1200


def _songs() -> List[Dict]:
    return load_catalog()


# --- Tools the model can call ------------------------------------------------
# Each returns a JSON-serializable dict and never raises. Results are trimmed
# to what the model needs, which keeps the context (and the trace) small.

def recommend_artists_for_profile(profile: str, start: int = 0, count: int = 5) -> dict:
    """Ranks recommended artists for a listener's taste profile, best match first.

    Call this first. If several artists have no upcoming shows, call it again
    with a larger `start` to get the next artists in the ranking.

    Args:
      profile: Name of the taste profile, e.g. "hip_hop_head" or "pop_happy".
      start: 0-based position in the ranking to start from. Use 5 to get artists 6-10.
      count: How many artists to return (1 to 10).

    Returns:
      {"profile", "taste", "artists": [{"rank", "artist", "score", "top_songs"}], "has_more"}.
    """
    if profile not in PROFILES:
        return {"ok": False, "error": f"Unknown profile '{profile}'. Valid: {', '.join(PROFILES)}"}
    try:
        validate_profile(PROFILES[profile], _songs(), name=profile)
    except ProfileError as e:
        return {"ok": False, "error": str(e)}
    start, count = max(0, int(start)), max(1, min(int(count), 10))
    ranking = rank_artists(PROFILES[profile], _songs())
    picks = []
    for rank, pick in enumerate(ranking, start=1):
        if rank > start + count:
            break
        if rank > start:
            picks.append({
                "rank": rank,
                "artist": pick.artist,
                "score": round(pick.score, 3),
                "top_songs": [
                    {"title": s["title"], "genre": s["genre"], "mood": s["mood"],
                     "score": round(sc, 3), "why": why}
                    for s, sc, why in pick.songs
                ],
            })
    has_more = next(ranking, None) is not None
    return {"ok": True, "profile": profile, "taste": describe(PROFILES[profile]),
            "artists": picks, "has_more": has_more}


def find_concerts(artist: str, city: Optional[str] = None, state: Optional[str] = None) -> dict:
    """Looks up an artist's upcoming concerts on SeatGeek in the next year.

    An empty "events" list means the artist has no listed shows (near that
    city, if one was given); that is a normal answer, not an error. Each
    event's "url" is its SeatGeek page, where tickets are sold and resold.

    Args:
      artist: Artist name exactly as returned by recommend_artists_for_profile.
      city: Optional city to search near, e.g. "Los Angeles".
      state: Optional two-letter US state code, e.g. "CA".

    Returns:
      {"ok", "artist", "events": [{"title", "datetime_local", "venue", "city", "state", "url"}], "mock"}.
      "mock": true means the events are labeled sample data, not real shows.
    """
    r = concerts.get_events(artist, city=city, state=state)
    if not r.get("ok"):
        return r
    keep = ("title", "datetime_local", "venue", "city", "state", "url")
    return {"ok": True, "artist": artist, "matched_by": r["matched_by"], "mock": r["mock"],
            "events": [{k: e.get(k) for k in keep} for e in r["events"]]}


def get_setlist(artist: str) -> dict:
    """Gets the artist's most recent concert setlist, with a Spotify link per song.

    If no usable setlist exists, "source" is "playlist_fallback" and
    "playlists" holds Spotify playlists named after the artist instead.

    Args:
      artist: Artist name exactly as returned by recommend_artists_for_profile.

    Returns:
      {"ok", "source", "setlist": {"date", "venue", "city", "url"}, "songs": [{"song", "spotify_url"}],
       "playlists": [{"name", "url"}], "notes"}.
    """
    r = setlists.setlist_with_links(artist)
    if not r.get("ok"):
        return r
    s = r.get("setlist")
    return {
        "ok": True,
        "source": r["source"],
        "setlist": {k: s.get(k) for k in ("date", "venue", "city", "url")} if s else None,
        "songs": [{"song": t["song"], "spotify_url": t["spotify"]["url"]} for t in r["tracks"]],
        "playlists": [{"name": p["name"], "url": p["url"]} for p in r["playlists"]],
        "notes": r["notes"],
    }


def get_top_tracks(artist: str) -> dict:
    """Gets the artist's Spotify profile link and their most popular tracks.

    Args:
      artist: Artist name exactly as returned by recommend_artists_for_profile.

    Returns:
      {"ok", "artist_url", "exact_match", "tracks": [{"name", "url"}]}. exact_match false
      means Spotify returned its closest guess, which may be a different artist.
    """
    r = spotify.artist_with_top_tracks(artist)
    if not r.get("ok"):
        return r
    return {"ok": True, "artist_url": r["artist"]["url"], "exact_match": r["artist"]["exact_match"],
            "tracks": [{"name": t["name"], "url": t["url"]} for t in r["top_tracks"]]}


TOOLS: Dict[str, Callable[..., dict]] = {
    f.__name__: f for f in (recommend_artists_for_profile, find_concerts, get_setlist, get_top_tracks)
}


def call_tool(name: str, args: Dict[str, Any]) -> dict:
    """Runs one tool call from the model. Bad names or arguments become error results."""
    fn = TOOLS.get(name)
    if fn is None:
        return {"ok": False, "error": f"Unknown tool '{name}'. Available: {', '.join(TOOLS)}"}
    try:
        return fn(**(args or {}))
    except (TypeError, ValueError) as e:  # wrong or missing arguments from the model
        return {"ok": False, "error": f"Bad arguments for {name}: {e}"}
    except Exception as e:  # noqa: BLE001 - a tool bug must not end the run
        return {"ok": False, "error": f"{name} failed unexpectedly ({type(e).__name__})"}


# --- Prompt ------------------------------------------------------------------

SYSTEM_INSTRUCTION = f"""You help a music listener find concerts by artists they will like.

Work in this order:
1. Call recommend_artists_for_profile for the user's profile.
2. Go down the ranking in order and call find_concerts for each artist (pass the
   user's city/state if they gave one). If an artist has no events, or the lookup
   fails, skip them and try the next artist. If you run out, call
   recommend_artists_for_profile again with a larger start. Stop when {WANT} artists
   have shows or you have checked {MAX_CANDIDATES} artists.
3. For each artist with shows, call get_setlist and get_top_tracks.
4. If no artist has shows, say so plainly, and still give setlists for the top {WANT} artists.

Before each set of tool calls, write one or two sentences saying what you are
about to do and why (for example, why you are skipping an artist).

Final answer, for each chosen artist: why they match the profile (from top_songs),
their upcoming shows (date, venue, city) each with its SeatGeek ticket/resale
link, their recent setlist link with a few song links, and their Spotify link.
Then list the artists you skipped and why. Use only URLs that appear in tool
results; never make up a link, date or venue. If a result has "mock": true, say
the shows are sample data.
"""


def user_prompt(profile: str, city: Optional[str], state: Optional[str]) -> str:
    where = ", ".join(p for p in (city, state) if p)
    loc = f' near {where} (city="{city or ""}", state="{state or ""}")' if where else " anywhere"
    return f'My taste profile is "{profile}". Find me concerts{loc}.'


# --- Agent loop --------------------------------------------------------------

@dataclass
class Step:
    """One model turn: its reasoning, any text, and the tool calls it made."""
    number: int
    thoughts: List[str] = field(default_factory=list)
    text: List[str] = field(default_factory=list)
    calls: List[Dict] = field(default_factory=list)  # {"name", "args", "result", "seconds"}


@dataclass
class AgentRun:
    profile: str
    city: Optional[str]
    state: Optional[str]
    model: str
    started: datetime
    steps: List[Step] = field(default_factory=list)
    final: str = ""
    stop_reason: str = ""
    error: Optional[str] = None
    fallback_reason: Optional[str] = None

    @property
    def tool_calls(self) -> int:
        return sum(len(s.calls) for s in self.steps)


def _make_client():
    from google import genai
    from src.tool_utils import require_key

    from google.genai import types

    return genai.Client(
        api_key=require_key("Gemini", config.GEMINI_API_KEY, "GEMINI_API_KEY"),
        http_options=types.HttpOptions(timeout=config.GEMINI_TIMEOUT_SECONDS * 1000),
    )


def _is_overloaded(e: Exception) -> bool:
    """True for errors worth retrying on another model: 503/504 or a client-side timeout."""
    if getattr(e, "code", None) in (503, 504):
        return True
    return "timeout" in type(e).__name__.lower() or "timed out" in str(e).lower()


def _generate(client, run, contents, gen_config):
    """
    Calls Gemini with run.model. If that model is overloaded or times out,
    switches the rest of the run to config.GEMINI_FALLBACK_MODEL (once).
    """
    try:
        return client.models.generate_content(model=run.model, contents=contents, config=gen_config)
    except Exception as e:  # noqa: BLE001 - re-raised unless we can fall back
        fallback = config.GEMINI_FALLBACK_MODEL
        if not fallback or run.model == fallback or not _is_overloaded(e):
            raise
        run.fallback_reason = f"{run.model} unavailable ({_describe_error(e)}); switched to {fallback}"
        run.model = fallback
        return client.models.generate_content(model=run.model, contents=contents, config=gen_config)


def _generation_config(client):
    from google.genai import types

    declarations = [
        types.FunctionDeclaration.from_callable(client=client, callable=fn, use_json_schema=True)
        for fn in TOOLS.values()
    ]
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        tools=[types.Tool(function_declarations=declarations)],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        # Thought summaries go into the trace as the model's reasoning.
        thinking_config=types.ThinkingConfig(include_thoughts=True),
        temperature=0.2,
    )


def run_agent(
    profile: str,
    city: Optional[str] = None,
    state: Optional[str] = None,
    *,
    client=None,
    model: str = config.GEMINI_MODEL,
    max_steps: int = MAX_STEPS,
    trace_path: Optional[Path] = TRACE_PATH,
) -> AgentRun:
    """
    Runs the function-calling loop until the model answers without calling a
    tool, or max_steps turns pass. Always returns an AgentRun (errors are put
    in run.error) and always appends the run to the trace file.
    """
    from google.genai import types

    run = AgentRun(profile, city, state, model, datetime.now())
    try:
        client = client or _make_client()
        gen_config = _generation_config(client)
        contents = [types.Content(role="user", parts=[types.Part(text=user_prompt(profile, city, state))])]

        for number in range(1, max_steps + 1):
            response = _generate(client, run, contents, gen_config)
            candidate = (response.candidates or [None])[0]
            if candidate is None or candidate.content is None:
                run.stop_reason = "model returned no content"
                break
            # Send the model's turn back as-is: it carries thought signatures
            # Gemini needs to continue its reasoning across tool calls.
            contents.append(candidate.content)

            step = Step(number)
            run.steps.append(step)
            calls = []
            for part in candidate.content.parts or []:
                if part.function_call:
                    calls.append(part.function_call)
                elif part.text and part.thought:
                    step.thoughts.append(part.text.strip())
                elif part.text:
                    step.text.append(part.text.strip())

            if not calls:
                run.final = "\n\n".join(step.text)
                run.stop_reason = "final answer"
                break

            responses = []
            for call in calls:
                args = dict(call.args or {})
                began = time.monotonic()
                result = call_tool(call.name, args)
                step.calls.append({"name": call.name, "args": args, "result": result,
                                   "seconds": time.monotonic() - began})
                responses.append(types.Part(function_response=types.FunctionResponse(
                    id=call.id, name=call.name, response={"result": result})))
            contents.append(types.Content(role="user", parts=responses))
        else:
            run.stop_reason = f"stopped after {max_steps} model turns without a final answer"
    except Exception as e:  # noqa: BLE001 - report API/key problems instead of crashing
        run.error = _describe_error(e)
        run.stop_reason = "error"
    finally:
        if trace_path:
            write_trace(run, trace_path)
    return run


def _describe_error(e: Exception) -> str:
    code = getattr(e, "code", None)
    message = getattr(e, "message", None) or str(e)
    # Keep it short; never echo request details.
    message = message.splitlines()[0][:300] if message else type(e).__name__
    return f"{type(e).__name__}{f' {code}' if code else ''}: {message}"


# --- Trace file --------------------------------------------------------------

def _short(value: Any, limit: int = TRACE_RESULT_CHARS) -> str:
    text = json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + f"... [{len(text) - limit} more chars]"


def _quote_block(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def format_trace(run: AgentRun) -> str:
    where = ", ".join(p for p in (run.city, run.state) if p) or "anywhere"
    lines = [
        f"## Run {run.started:%Y-%m-%d %H:%M:%S}: `{run.profile}`, {where}",
        "",
        f"- Model: `{run.model}`",
        f"- Model turns: {len(run.steps)}, tool calls: {run.tool_calls}",
        f"- Stopped: {run.stop_reason or 'unknown'}",
    ]
    if run.fallback_reason:
        lines.append(f"- Fallback: {run.fallback_reason}")
    if run.error:
        lines.append(f"- Error: {run.error}")
    lines += ["", "**Prompt:** " + user_prompt(run.profile, run.city, run.state), ""]

    for step in run.steps:
        lines += [f"### Turn {step.number}", ""]
        for t in step.thoughts:
            lines += ["**Reasoning (thought summary):**", "", _quote_block(t), ""]
        if step.calls:  # text in a turn that also calls tools is intermediate reasoning
            for t in step.text:
                lines += ["**Reasoning:**", "", _quote_block(t), ""]
        for c in step.calls:
            args = ", ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in c["args"].items())
            status = "ok" if c["result"].get("ok") else f"error: {c['result'].get('error')}"
            lines += [
                f"**Tool call:** `{c['name']}({args})` ({status}, {c['seconds']:.1f}s)",
                "",
                "```json",
                _short(c["result"]),
                "```",
                "",
            ]
    lines += ["### Final answer", "", run.final or "_(none)_", "", "---", ""]
    return "\n".join(lines)


def write_trace(run: AgentRun, path: Path = TRACE_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        if new_file:
            f.write("# Agent traces\n\nOne section per `src/agent.py` run, newest last.\n\n")
        f.write(format_trace(run))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the Gemini concert agent for a profile.")
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("city", nargs="?")
    parser.add_argument("--state")
    args = parser.parse_args()
    result = run_agent(args.profile, args.city, args.state)
    print(result.final or f"Agent failed: {result.error or result.stop_reason}")
    print(f"\n(trace: {TRACE_PATH.relative_to(ROOT)})")
