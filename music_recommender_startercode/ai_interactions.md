# AI Interactions: Stretch Features

This file documents the stretch features this project implements.

| Stretch feature | Status | Where |
|---|---|---|
| Agentic Workflow Enhancement | Implemented | `src/agent.py`, traces in [`logs/agent_traces.md`](logs/agent_traces.md) |
| Test Harness or Evaluation Script | Implemented | `src/evaluate.py`, reports in [`logs/`](logs/) |
| RAG Enhancement | Not attempted | |
| Fine-Tuning or Specialization | Not attempted | |

---

## Agentic Workflow Enhancement

### What the agent does

`src/agent.py` does the same job as the fixed pipeline (`src/pipeline.py`), except that a Gemini model (`gemini-3.5-flash`) decides which tools to call and in what order. The job is to find 3 recommended artists who have upcoming shows, then collect each one's setlist and Spotify top tracks.

```bash
python3 -m src.main festival_edm --agent
python3 -m src.agent hip_hop_head --city "Los Angeles"
```

**Tools the model can call.** Each tool is a typed Python function with a Google-style docstring, which the SDK turns into a function declaration. Every tool returns a dict and never raises an error, so a failed lookup comes back to the model as data it can reason about.

| Tool | Purpose |
|---|---|
| `recommend_artists_for_profile(profile, start, count)` | Ranked artists for the profile. Calling it again with a larger `start` pages further down the ranking. Returns the guardrail error if the profile is invalid. |
| `find_concerts(artist, city, state)` | SeatGeek upcoming shows |
| `get_setlist(artist)` | Most recent setlist.fm setlist with Spotify song links |
| `get_top_tracks(artist)` | Spotify artist link and top tracks |

**Decision-making chain.** The system instruction gives the model a plan, but the model makes the decisions:
1. Rank the artists.
2. Check shows in rank order.
3. Skip any artist with no shows, and fetch more artists if it runs out.
4. Stop at 3 artists with shows or 10 checked.
5. Enrich the chosen artists with setlists and top tracks.
6. Fall back to setlists alone if no artist has shows.

Before each set of tool calls, it must write a sentence saying what it is about to do and why. It may only use URLs that appear in tool results.

**Loop control.** Automatic function calling is turned off, and `run_agent()` runs the loop itself: send the conversation, run every tool call the model asks for, return the results, and repeat. This gives a hard limit of 15 model turns, handles unknown tool names and API errors cleanly, and lets every step be logged. Thinking is enabled (`include_thoughts=True`), so the model's thought summaries are captured too.

### Where the reasoning traces are saved

Every run is appended to **[`logs/agent_traces.md`](logs/agent_traces.md)**, which is committed to the repo. Each run records:
- the prompt
- the model's thought summary and visible reasoning for each turn
- every tool call with its arguments, status and duration
- a trimmed copy of each tool result
- the final answer

### Example decision chain from the trace

Run from 2026-11-15, `festival_edm`, shows anywhere: 6 model turns and 18 tool calls. Each row summarizes one turn from the trace:

| Turn | Model's reasoning (quoted from the trace) | Tool calls | Outcome |
|---|---|---|---|
| 1 | "I will start by recommending top artists for the 'festival_edm' taste profile to find matching artists." | `recommend_artists_for_profile` | Ranks 1–5: Alesso, Joel Corry, Riton, Tiësto, MEDUZA |
| 2 | "I will now search for upcoming concerts for the top ranked artists in order..." | `find_concerts` × 5 | Alesso and Tiësto have shows; the other 3 don't |
| 3 | "Since Joel Corry, Riton, and MEDUZA have no upcoming shows, I will fetch the next 5 artists from the recommendation ranking to find a third artist with scheduled concerts." | `recommend_artists_for_profile(start=5, count=5)` | Ranks 6–10 |
| 4 | "I will check upcoming concerts for Regard, James Hype, Marshall Jefferson, Majestic, and Inner City to find a third artist with shows." | `find_concerts` × 5 | James Hype has shows |
| 5 | Thought summary: "We've got our list of artists with confirmed shows: Alesso, Tiësto, and James Hype. Now, let's refocus on ... step 3" | `get_setlist` × 3, `get_top_tracks` × 3 | Setlists and Spotify links for the 3 artists |
| 6 | Checks each artist's match reason and links before answering | none | Final answer: 3 artists with shows, ticket links and setlists, plus the skipped artists and why |

### What the trace showed

- **The agent made the same choices as the fixed pipeline.** Both picked Alesso, Tiësto and James Hype and skipped the same artists. This shows the model followed the decision chain correctly.
- **It was less efficient.** The agent made 18 tool calls in about 43 s, while the pipeline needed about 10 s and 7 SeatGeek checks. The trace explains why: in turn 4 the agent checked ranks 6–10 in one batch, so it checked ranks 8–10 even though James Hype (rank 7) already gave it a third artist. A fixed loop stops at the first success, but the model planned in batches of five.
- **Limit:** the output guardrail that checks each artist against Spotify (see README) applies to the pipeline. The agent's final answer is free text, so it is guided by the "only use URLs from tool results" instruction rather than filtered by code.

Tests: `tests/test_phase4.py` runs the agent loop against a scripted fake Gemini client (no network). It covers trace file writing, unknown tool names, the step limit and API errors.

---

## Test Harness / Evaluation Script

### What the script does

`src/evaluate.py` runs the system on predefined inputs and prints a pass/fail summary. It exits with code 0 only if every check passes.

```bash
python3 -m src.evaluate                  # live APIs
python3 -m src.evaluate --offline        # sample data, no API keys needed
python3 -m src.evaluate --profiles late_night_focus --out logs/x.md
```

**Predefined inputs:**
- **4 taste profiles** run through the full pipeline (`hip_hop_head`, `pop_happy`, `metalhead`, `sad_songwriter`). Each profile is scored on 5 checks: profile valid, artists found, events returned, links valid, Spotify verified.
- **9 input guardrail cases.** One valid profile, a typo'd genre, an unknown mood, an out-of-range energy, popularity on the wrong scale, a string where a number belongs, a missing key, a typo'd key, and a list instead of a dict.
- **3 output guardrail cases.** The #1 artist is not found on Spotify, only fuzzy-matched, or Spotify is down. In each case the script checks that the artist is dropped and replaced with the next one.

### Results

| Run | Score | Report |
|---|---|---|
| Live APIs, 2026-11-15 | **31/32** | [`logs/phase5_eval_live.md`](logs/phase5_eval_live.md) |
| Live APIs, `late_night_focus`, 2026-11-15 | **16/17** (no shows found; shows the Spotify guardrail on real data) | [`logs/phase5_eval_live_late_night.md`](logs/phase5_eval_live_late_night.md) |
| Offline (sample data), 2026-11-15, re-run 2026-11-16 | **32/32** | [`logs/phase5_eval_offline.md`](logs/phase5_eval_offline.md) |

Summary printed by the live run:

```
| profile        | profile valid | artists found | events returned | links valid | spotify verified |
| hip_hop_head   | PASS          | PASS          | FAIL            | PASS        | PASS             |
| pop_happy      | PASS          | PASS          | PASS            | PASS        | PASS             |
| metalhead      | PASS          | PASS          | PASS            | PASS        | PASS             |
| sad_songwriter | PASS          | PASS          | PASS            | PASS        | PASS             |

Summary: 31/32 checks passed (4 profiles, 12 guardrail examples).
```

### What the evaluation caught

- **The one live FAIL is a real data gap, not a bug.** None of `hip_hop_head`'s top 10 artists had SeatGeek shows in the next year, so the pipeline fell back to showing its top 3 artists without concerts, as designed.
- **It found a gap in the first version of the validator.** `popularity: 0.85` (a 0–1 value on a 0–100 scale) fell inside the allowed range and was accepted. Popularity now has to be a whole number, and the error message suggests 85.
- **The output guardrail triggered on real data.** In `late_night_focus`, "Magn Us" resolved to *Magnus Ferrell* on Spotify and "Von Von Bon" to *King Von*. Before the guardrail, these were shown with the wrong artist's link. Now they are skipped and the next artists are shown.

Tests: `tests/test_guardrails.py` includes a test that runs the offline evaluation and requires it to pass.
