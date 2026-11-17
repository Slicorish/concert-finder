# Architecture

How a request moves through Concert Finder, from a taste profile to artist cards with shows, ticket links and setlists. Every box below is a real file or function in `src/`, and every arrow is a real call.

## Pipeline

```mermaid
flowchart TD
    subgraph IN["Input"]
        UI["CLI: src/main.py<br/>or web app: app.py"]
        PROF["Taste profile<br/>src/profiles.py"]
        LOC["Optional location<br/>ZIP + radius, or city / state"]
    end

    subgraph GUARD_IN["Input guardrails: src/guardrails.py"]
        VP["validate_profile()<br/>unknown genre / mood / key,<br/>out-of-range or non-numeric values"]
        VZ["validate_postal_code()<br/>5-digit ZIP, radius 1 to 200 mi"]
    end

    subgraph REC["Recommender: src/recommender.py"]
        CAT[("data/songs.csv<br/>3,042 songs<br/>built by scripts/build_songs_csv.py")]
        SCORE["_score() + explain_song()<br/>weighted match per song, 0 to 1"]
    end

    subgraph AGG["Artist aggregation: src/artists.py"]
        RANK["rank_artists()<br/>group songs by artist,<br/>artist score = best song"]
    end

    subgraph PIPE["Orchestration: src/pipeline.py"]
        RUN["run_report() → run_pipeline()<br/>walk ranking, skip artists with no shows,<br/>stop at 3 with shows or 10 checked"]
    end

    subgraph TOOLS["Live tools: every call returns a dict, never raises"]
        SG["SeatGeek<br/>src/concerts.py: get_events()"]
        LOOK["src/lookup.py: look_up_artist()<br/>runs Spotify + setlist in parallel"]
        SP["Spotify<br/>src/spotify.py: artist_with_top_tracks()"]
        SL["setlist.fm<br/>src/setlists.py: setlist_with_links()"]
    end

    subgraph GUARD_OUT["Output guardrail"]
        CS["check_spotify()<br/>exact name match, or drop the artist<br/>and backfill from the ranking"]
    end

    subgraph ALERT["Alerts: src/alerts.py"]
        AL["check_alerts()<br/>shows not seen before"]
        SEEN[("data/alerts_seen.json")]
    end

    OUT["Output<br/>artist cards: why they match, shows + SeatGeek links,<br/>Spotify link + top tracks, recent setlist, skipped artists"]

    UI --> PROF --> VP
    UI --> LOC --> VZ
    VP -- "ProfileError: stop before any API call" --> UI
    VP --> RUN
    VZ --> RUN
    RUN --> RANK
    RANK --> SCORE
    CAT --> SCORE
    RUN -- "one artist at a time, in rank order" --> SG
    RUN -- "artists with shows" --> LOOK
    LOOK --> SP
    LOOK --> SL
    SL -- "song links, playlist fallback" --> SP
    SP --> CS
    CS -- "verified" --> OUT
    CS -- "failed: try next artist" --> RUN
    RUN -- "events already fetched" --> AL
    AL <--> SEEN
    AL --> OUT
```

**Demo mode.** `run_report(demo=True)` swaps SeatGeek, Spotify and setlist.fm for the labeled sample data in `src/fakes.py`, so the same path runs without API keys.

## Optional Gemini agent

`--agent` in the CLI, or the Gemini toggle in the app, replaces the fixed pipeline with a model that chooses the tool calls itself. It uses the same guardrail, ranking and tool functions.

```mermaid
flowchart TD
    UI["src/main.py --agent<br/>or app.py Gemini toggle"] --> RA["run_agent()<br/>src/agent.py, max 15 model turns"]
    RA <-->|"function calls and results"| GEM["Gemini<br/>GEMINI_MODEL, falls back to<br/>GEMINI_FALLBACK_MODEL on 503 / 504"]
    RA --> T1["recommend_artists_for_profile()<br/>validate_profile() + rank_artists()"]
    RA --> T2["find_concerts()<br/>concerts.get_events()"]
    RA --> T3["get_setlist()<br/>setlists.setlist_with_links()"]
    RA --> T4["get_top_tracks()<br/>spotify.artist_with_top_tracks()"]
    RA --> TR[("logs/agent_traces.md")]
    RA --> ANS["Final answer: Markdown text written by Gemini"]
```

**Differences from the fixed pipeline.**
- The agent searches by city only. The app turns the Gemini toggle off for ZIP code searches, and the CLI rejects `--zip` with `--agent`.
- The final answer is free text, so it doesn't go through `check_spotify()`. The system instruction tells the model to use only URLs that appear in tool results, but the code doesn't enforce that.
- It doesn't record alerts.

## Where each box lives

| Box | Code |
|---|---|
| CLI / web app | `src/main.py: main()`, `app.py` |
| Taste profile | `src/profiles.py: PROFILES` |
| Input guardrails | `src/guardrails.py: validate_profile()`, `validate_postal_code()` |
| Recommender | `src/recommender.py: load_catalog()`, `_score()`, `explain_song()`, `recommend_songs()` |
| Artist aggregation | `src/artists.py: rank_artists()`, `recommend_artists()` |
| Orchestration | `src/pipeline.py: run_report()`, `run_pipeline()` |
| SeatGeek | `src/concerts.py: get_events()` |
| Spotify | `src/spotify.py: artist_with_top_tracks()`, `find_track()`, `search_playlists()` |
| setlist.fm | `src/setlists.py: setlist_with_links()` |
| Parallel lookups | `src/lookup.py: look_up_artist()` |
| Output guardrail | `src/guardrails.py: check_spotify()` |
| Alerts | `src/alerts.py: check_alerts()`, `AlertStore` |
| Output formatting | `src/main.py: format_report()`, `app.py: show_artist()` |
| Gemini agent | `src/agent.py: run_agent()` and its four tools |
| Sample data | `src/fakes.py: fake_events()`, `fake_lookup()` |

The top songs and top artists views (`--songs`, `--artists`, and the app's **Top songs** and **Top artists** tabs) call `recommend_songs()` and `recommend_artists()` directly and make no API calls.
