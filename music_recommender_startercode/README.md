# 🎵 Concert Finder: extending the VibeMatcher 1.0 music recommender

## Overview

**The original project: VibeMatcher 1.0.** VibeMatcher is a content-based music recommender that runs from the command line. You describe your taste as a profile: a favorite genre, a favorite mood, and target values for numeric traits such as energy, valence and tempo. It then scores every song in a small hand-built catalog (23 songs) by how closely the song matches that profile. Each song gets a weighted score from 0 to 1, a related genre or mood earns partial credit, and the top 5 songs are printed with the reasons behind each score. The weights are hand-picked, so every result can be explained. The system doesn't learn from listening history.

**The extension: Concert Finder.** Concert Finder turns those song scores into a concert-planning tool. Pick a taste profile and, optionally, a ZIP code and radius (or a city). Concert Finder recommends artists and shows each one's upcoming shows with ticket links, a Spotify link with top tracks, and their most recent setlist. The changes from VibeMatcher are:

| Area | VibeMatcher 1.0 | Concert Finder |
|---|---|---|
| Catalog | 23 hand-made songs | 3,042 real songs from a Kaggle Spotify dataset (104 genres, 1,941 artists) |
| Output | Top 5 songs | Top artists, each ranked by their best-matching song |
| Live data | None | Spotify (artist, top tracks), SeatGeek (upcoming shows), setlist.fm (recent setlists) |
| Orchestration | One function call | A fixed pipeline that skips artists with no shows and moves to the next one, plus an optional Gemini agent that chooses the tool calls itself |
| Alerts | None | Reports shows that weren't listed the last time a profile was checked |
| Reliability | No input checks (a typo was silently ignored, a bad value crashed) | Profile validation before any API call, Spotify identity check on every artist shown, and an evaluation script |
| Interface | CLI | CLI and a Streamlit web app, including a demo mode that needs no API keys |

**Architecture:** see [docs/architecture.md](docs/architecture.md) for a diagram of how a request flows from the profile through the guardrails, recommender and artist ranking to SeatGeek, Spotify and setlist.fm, plus the optional Gemini agent path.

---

## Setup

Developed and tested on Python 3.14. Run every command from the `music_recommender_startercode/` folder.

1. **Create and activate a virtual environment.**

   ```bash
   cd music_recommender_startercode
   python3 -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows
   ```

2. **Install the dependencies.**

   ```bash
   pip install -r requirements.txt
   ```

3. **Add API keys (optional).** Copy the template and fill in your keys:

   ```bash
   cp .env.example .env
   ```

   | Variable | Where to get it | Used for |
   |---|---|---|
   | `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | developer.spotify.com (app owner needs Premium for development mode) | Artist check, top tracks, setlist song links |
   | `SEATGEEK_CLIENT_ID` | platform.seatgeek.com (use the client **ID**, not the secret) | Upcoming shows and ticket links |
   | `SETLISTFM_API_KEY` | api.setlist.fm | Recent setlists |
   | `GEMINI_API_KEY` | aistudio.google.com | Only for `--agent` mode |
   | `GEMINI_MODEL` (optional) | any Gemini model name, e.g. `gemini-3.5-flash-lite` | Which model the agent uses (default `gemini-3.5-flash`). Set this if the default model is overloaded. `GEMINI_FALLBACK_MODEL` (default `gemini-3.5-flash-lite`) sets the fallback the same way. |

   **No keys?** Add `--demo` to any CLI command. The web app also switches to demo mode on its own when the keys are missing. Demo mode uses the labeled sample data in `src/fakes.py`.

4. **Run it.**

   ```bash
   streamlit run app.py                                       # web app
   python3 -m src.main festival_edm                           # CLI: artists, shows, setlists, alerts
   python3 -m src.main pop_happy --zip 90012 --radius 30      # shows within 30 miles of a ZIP code
   python3 -m src.main metalhead "Chicago" --state IL         # only shows in that exact city
   python3 -m src.main festival_edm --demo                    # sample data, no keys needed
   python3 -m src.main hip_hop_head --artists                 # top 5 artists only (no API calls)
   python3 -m src.main hip_hop_head --songs                   # the original VibeMatcher top-5 songs
   python3 -m src.main festival_edm --agent                   # Gemini chooses the tool calls (~45 s)
   python3 -m src.main --help                                 # every option
   ```

   Profiles: `late_night_focus`, `hip_hop_head`, `pop_happy`, `metalhead`, `sad_songwriter`, `festival_edm`, `reggaeton_party`, `front_porch_country`, `soca_dancehall`, `smooth_rnb`, `hip_hop_gym` (defined in `src/profiles.py`).

5. **Test it.**

   ```bash
   python3 -m pytest                       # 127 tests, no network or keys needed
   python3 -m src.evaluate --offline       # reliability evaluation with sample data
   python3 -m src.evaluate                 # same evaluation against the live APIs
   ```

---

## Sample output

These are live runs from 2026-11-16. Shows and setlists change from day to day, so your output will differ. Long sections are cut where you see `...`.

### `festival_edm`, shows anywhere

The #1 artist had a show, but #2 and #3 didn't, so the pipeline kept going down the ranking until it had 3 artists with shows.

```
============================================================
festival_edm  ·  edm / euphoric  ·  shows anywhere
============================================================
🔔 4 NEW SHOW(S) (first check, all listed shows)
   • Tiësto: 2026-11-21 22:30 · Omnia Las Vegas, Las Vegas, NV
   • Alesso: 2026-12-31 22:00 · Delta Center, Salt Lake City, UT
   ...
────────────────────────────────────────────────────────────
#1  Alesso  (match 0.95)
    Why: "When I’m Gone (with Katy Perry)" (edm · euphoric): genre match (edm) +0.20; mood match (euphoric) +0.20; energy close to target +0.15; valence close to target +0.08 ...
    Spotify: https://open.spotify.com/artist/4AVFqumd2ogHFlRbKIjp1t
    Top tracks: Heroes (we could be), I Like It (with Nate Smith), Under Control (feat. Hurts)
    Upcoming shows (1):
      • 2026-12-31 22:00  Delta Center, Salt Lake City, UT
          Tickets / resale (SeatGeek): https://seatgeek.com/post-malone-tickets/salt-lake-city-utah-delta-center-1-2026-12-31-10-pm/concert/18414663
    Setlist: none usable on setlist.fm; Spotify playlists instead:
      ALESSO SETLIST: https://open.spotify.com/playlist/1Z9eY1jjBWSRRHvN9KK14H
      ...
────────────────────────────────────────────────────────────
#4  Tiësto  (match 0.93)
    Why: "Hot In It" (edm · euphoric): genre match (edm) +0.20; mood match (euphoric) +0.20; energy close to target +0.14; valence close to target +0.07 ...
    Spotify: https://open.spotify.com/artist/2o5jDhtHVPhrJdv3cEQ99Z
    Top tracks: Wasted, Thank You (Not So Bad), 10:35
    Upcoming shows (3):
      • 2026-11-21 22:30  Omnia Las Vegas, Las Vegas, NV
      ...
    Recent setlist (2026-09-27, Warehouse Stage, San Francisco): https://www.setlist.fm/setlist/tiesto/2026/warehouse-stage-san-francisco-ca-1b758184.html
      Adagio for Strings: https://open.spotify.com/track/7nHvS6UUhz2gJhj8TIROLX
      Silence: https://open.spotify.com/track/2OP7UAuQF1OJbjeYXa5fhm
      ...
────────────────────────────────────────────────────────────
#7  James Hype  (match 0.88)
    Why: "Ferrari - Oliver Heldens Remix" (deep house · euphoric): genre related (deep house ~ edm) +0.10; mood match (euphoric) +0.20; ...
    ...
────────────────────────────────────────────────────────────
Skipped (checked, then moved on to the next artist):
   #2 Joel Corry: no upcoming shows in the next year
   #3 Riton: no upcoming shows in the next year
   #5 MEDUZA: no upcoming shows in the next year
   #6 Regard: no upcoming shows in the next year
```

### `metalhead "Chicago" --state IL`, shows in a city

With a city given, the pipeline only counts shows at venues in that exact city. It checked the top 10 artists and found 2 with Chicago shows.

```
============================================================
metalhead  ·  metal / aggressive  ·  shows Chicago, IL
============================================================
🔔 2 NEW SHOW(S) (first check, all listed shows)
   • The Plot In You: 2027-04-15 19:00 · The Salt Shed - Indoors, Chicago, IL
   • Slipknot: 2027-07-25 18:30 · Soldier Field, Chicago, IL
────────────────────────────────────────────────────────────
#2  Slipknot  (match 0.96)
    Why: "Psychosocial" (metal · aggressive): genre match (metal) +0.20; mood match (aggressive) +0.20; energy close to target +0.14; valence close to target +0.08 ...
    Spotify: https://open.spotify.com/artist/05fG473iIaoy82BF1aGhL8
    Top tracks: Duality, Psychosocial, The Devil in I
    Upcoming shows (1):
      • 2027-07-25 18:30  Soldier Field, Chicago, IL
          Tickets / resale (SeatGeek): https://seatgeek.com/slipknot-tickets/chicago-illinois-soldier-field-2027-07-25-6-30-pm/concert/18626573
    Recent setlist (2025-07-19, Ohio State Reformatory, Mansfield): https://www.setlist.fm/setlist/slipknot/2025/ohio-state-reformatory-mansfield-oh-3b5d0cac.html
      (sic): https://open.spotify.com/track/5u2qiqQGUBy8fvXTvs9i2X
      People = Shit: https://open.spotify.com/track/0Y2i84QWPFiFHQfEQDgHya
      ...
      ... 6 more on setlist.fm
────────────────────────────────────────────────────────────
#3  The Plot In You  (match 0.96)
    ...
────────────────────────────────────────────────────────────
Skipped (checked, then moved on to the next artist):
   #1 Alice Cooper: no upcoming shows near Chicago, IL
   #4 Deftones: no upcoming shows near Chicago, IL
   ...
   #10 Cradle Of Filth: no upcoming shows near Chicago, IL
```

### `hip_hop_head --artists`, artist ranking only

This view makes no API calls. Each artist is ranked by their best-matching song in the catalog, and their top 2 songs are shown with the reasons for each score.

```
============================================================
TOP 5 ARTISTS  (3042 songs scanned, ranked by best song)
Profile: hip hop / confident
============================================================
#1  AP Dhillon  (0.96, 2 song(s) in catalog)
    • Excuses · hip hop · confident · 0.96
        genre match (hip hop) +0.20; mood match (confident) +0.20; energy close to target +0.14; valence close to target +0.07; ...
    • Summer High · hip hop · happy · 0.68
        genre match (hip hop) +0.20; acousticness close to target +0.06; ...
#2  Kendrick Lamar  (0.94, 3 song(s) in catalog)
    • All The Stars (with SZA) · hip hop · confident · 0.94
    • HUMBLE. · hip hop · confident · 0.91
#3  Travis Scott  (0.94, 3 song(s) in catalog)
    • goosebumps · hip hop · confident · 0.94
    • SICKO MODE · hip hop · confident · 0.93
#4  Drake  (0.92, 3 song(s) in catalog)
    • One Dance · hip hop · confident · 0.92
    • Jimmy Cooks (feat. 21 Savage) · hip hop · confident · 0.90
#5  J. Cole  (0.91, 1 song(s) in catalog)
    • No Role Modelz · hip hop · confident · 0.91
```

---

## Guardrails

Concert Finder checks data in two places. **Input guardrails** (`validate_profile()` in `src/guardrails.py`) check the profile before any API call is made. **Output guardrails** (`check_spotify()`) check that every artist shown is the real artist on Spotify, not Spotify's closest guess. If an artist fails, it is dropped and the next artist in the ranking takes its place.

### Input guardrail examples

| Input | Behavior | Result |
|---|---|---|
| `genre='hiphop'` (typo) | Rejected before any API call | `unknown genre 'hiphop': no song in the catalog has it. Did you mean 'hip hop' or 'trip hop' or 'pop'?` |
| `mood='angry'` | Rejected | `unknown mood 'angry': no song in the catalog has it. Known moods: aggressive, chill, confident, energetic, euphoric, happy, melancholic, relaxed, sad.` |
| `energy=1.5` | Rejected | `'energy' = 1.5 is out of range [0, 1]` |
| `popularity=0.85` (0–1 value on a 0–100 scale) | Rejected | `'popularity' must be a whole number from 0 to 100, got 0.85. Did you mean 85?` |
| `tempo_bpm='fast'` | Rejected | `'tempo_bpm' must be a number, got str 'fast'` |
| Profile with no `mood` | Rejected | `missing required key 'mood'` |
| `enrgy=0.8` (typo'd key) | Rejected | `unknown key 'enrgy'. Did you mean 'energy' or 'genre'? ...` |
| `['pop', 'happy']` (not a dict) | Rejected | `expected a dict of preferences, got list` |
| `pop_happy` (valid) | Accepted | Pipeline runs |

If a profile has several problems, they are all listed in one error. The CLI prints them and exits with code 2.

**Location checks** (`validate_postal_code()`) run before a ZIP code search:

| Input | Behavior | Result |
|---|---|---|
| `--zip LA` | Rejected | `'LA' isn't a ZIP code. Use 5 digits, e.g. 90012 (or a Canadian postal code like M5V 3L9).` |
| `--zip 90012 --radius 0` | Rejected | `radius must be a whole number of miles from 1 to 200, got 0` |
| `--zip 90012 --agent` | Rejected | `--zip isn't supported with --agent (the agent searches by city name).` |
| `state='C1'` (app, city search) | Rejected | `State must be a two-letter code like CA, got 'C1'.` |

### Output guardrail examples

| Input | Behavior | Result |
|---|---|---|
| #1 artist `Ed Sheeran` not found on Spotify | Dropped #1, backfilled with #4 | Shown: Harry Styles, Olivia Rodrigo, Rema. Skipped: `not verified on Spotify (No Spotify artist found for 'Ed Sheeran')` |
| Spotify returns only a fuzzy match | Dropped #1, backfilled with #4 | Skipped: `not verified on Spotify (closest match was 'Ed Sheeran Tribute Band', not 'Ed Sheeran')` |
| Spotify unavailable (HTTP 429) | Dropped #1, backfilled with #4 | Skipped: `not verified on Spotify (Spotify rate limit reached (HTTP 429))` |
| **Real case found during a live run:** `late_night_focus` artist "Magn Us" | Spotify's closest match was *Magnus Ferrell* | Artist skipped. Before this guardrail, it was shown with the wrong artist's link |

### Evaluation script output

`python3 -m src.evaluate` runs 4 profiles through the full pipeline against the live APIs. For each profile it checks 5 things: the profile is valid, artists were found, events were returned, links are well formed, and every artist shown is verified on Spotify. It then runs the 12 guardrail cases above. Live run from 2026-11-15 (full report in `logs/phase5_eval_live.md`):

```
| profile        | profile valid | artists found | events returned | links valid | spotify verified |
|----------------|---------------|---------------|-----------------|-------------|------------------|
| hip_hop_head   | PASS          | PASS          | FAIL            | PASS        | PASS             |
| pop_happy      | PASS          | PASS          | PASS            | PASS        | PASS             |
| metalhead      | PASS          | PASS          | PASS            | PASS        | PASS             |
| sad_songwriter | PASS          | PASS          | PASS            | PASS        | PASS             |

### hip_hop_head
- **PASS** artists found: 3/3: AP Dhillon, Kendrick Lamar, Travis Scott
- **FAIL** events returned: 0 event(s) across 0 artist(s)
- **PASS** links valid: 57/57 well formed
- skipped: #4 Drake (no upcoming shows in the next year); #5 J. Cole (...); ... #10 Wet Wet Wet (...)

Summary: 31/32 checks passed (4 profiles, 12 guardrail examples).
```

The one FAIL is real: none of `hip_hop_head`'s top 10 artists had SeatGeek shows in the next year, so the pipeline fell back to showing its top 3 artists without concerts. The offline run (`--offline`, with sample data) passes 32/32.

**What this doesn't cover:** "links valid" checks that each link is well formed and came from that service's API, but it doesn't open the link. The Spotify check only applies to the fixed pipeline. In `--agent` mode, the final answer is free text written by Gemini and isn't filtered the same way.

---

## How the scoring works

Each song has 11 scored traits. For genre and mood, a match earns full credit and a related value (for example deep house ~ edm, or sad ~ melancholic) earns half. For numeric traits, the score is `1 − |song − target| / range`, so a song scores best when it sits close to the target, not when its value is simply high or low. Tempo, popularity and duration use ranges of 100 BPM, 100 points and 300 s. The weights sum to 1:

| genre | mood | energy | valence | speechiness | acousticness | instrumentalness | danceability | tempo | popularity | duration |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.20 | 0.20 | 0.15 | 0.08 | 0.08 | 0.07 | 0.07 | 0.04 | 0.04 | 0.04 | 0.03 |

An artist's score is their best song's score. Ties are broken by mean song score, then by name. See [Artist ranking](#artist-ranking-phase-2) for why "best" beat "mean".

---

## Implementation notes by phase

### Dataset (Phase 1)

`data/songs.csv` is generated by `scripts/build_songs_csv.py` from the Kaggle
[Spotify Tracks Dataset](https://www.kaggle.com/datasets/maharshipandya/spotify-tracks-dataset)
(114k tracks, BSD license). See the script's docstring for how to download the raw file
into `data/raw/` (git-ignored) and rebuild. The built CSV is committed, so you don't need to download anything to run the project.

- **Subsample:** 3,042 songs. Tracks must have popularity of at least 40, with at most 3 per artist and 30 per genre, most popular first. Popularity was used as a stand-in for "popular and touring" before the SeatGeek lookup existed.
- **Artists:** the raw `artists` field is split on `;`. `artist` is the primary (first) artist and `all_artists` lists everyone, separated by `|`.
- **Genres:** Spotify slugs are normalized (`hip-hop` to `hip hop`, `r-n-b` to `r&b`). Non-music genres and mood-like playlists (comedy, kids, happy, sad, chill, party, ...) are dropped. There is no `lofi` genre; `study` is the closest.
- **Mood:** derived from valence and energy on a 3x3 grid:

| energy \ valence | < 0.35 | 0.35 to 0.60 | >= 0.60 |
|---|---|---|---|
| >= 0.75 | aggressive | energetic | euphoric |
| 0.50 to 0.75 | melancholic | confident | happy |
| < 0.50 | sad | chill | relaxed |

  Moods are only as good as Spotify's valence and energy estimates, and the cut points are my own choice, so treat them as a coarse label.
- **Related credit:** `RELATED_GENRES` and `RELATED_MOODS` in `src/recommender.py` were rewritten for these values. A test checks that every value in them exists in the data.

### Artist ranking (Phase 2)

`src/artists.py` turns song scores into artist recommendations. It scores every song with the same rule as `recommend_songs()`, groups the songs by primary artist, gives each artist one score, and keeps the top 3 to 5 artists (5 by default). Each artist is shown with their best 2 songs and the reasons behind those scores. `python3 -m src.artists` compares the ranking rules on every profile.

**Ranking rule: best song.** I compared two rules on all 11 profiles:

- **best**: the artist's highest song score
- **mean**: the average of all the artist's song scores

| | best | mean |
|---|---|---|
| Picks with only 1 song in the catalog (out of 55) | 20 | 43 |
| Average catalog songs per picked artist | 2.1 | 1.4 |
| Overlap between the two rules' top 5 | 2 to 4 artists per profile | |

"Mean" mostly rewards having fewer songs. The catalog holds at most 3 songs per artist, and an artist's other songs often fall in a different genre or mood. So any artist with more than one song gets pulled down, while a one-song artist's average equals their best. Under "mean", Kendrick Lamar was the only multi-song artist left in hip_hop_head's top 3, and pop_happy's top 5 were all one-song artists. "Best" kept well-known artists with a strong match (Kendrick Lamar, Drake, Maluma, Slipknot, Tiësto, Sean Paul), who are also the most likely to be touring. The trade-off is that "best" can rank an artist highly on one song that is unusual for them. Showing the matching songs next to each artist makes that visible.

**Profiles.** Eight profiles were added to cover more genre families, moods and languages: `metalhead`, `sad_songwriter`, `festival_edm`, `reggaeton_party`, `front_porch_country`, `soca_dancehall`, `smooth_rnb` and `hip_hop_gym`. The dataset has no soca genre, so `soca_dancehall` matches on dancehall and sets its numeric targets toward soca (more energy, higher valence, faster tempo). `smooth_rnb` targets the `soul` genre because Spotify's `r&b` label in this dataset mostly holds oldies and drill, while modern R&B (Frank Ocean, Alicia Keys, Ty Dolla $ign) is filed under soul. `hip_hop_gym`'s targets come from the catalog's own hip hop songs: none are tagged aggressive and the most energetic is 0.85, so higher targets pulled in trip hop instead. A test checks that no two profiles share more than one top artist.

### Tools (Phase 3)

Three tools look up live information about a recommended artist. Each one is a single function that returns a dict and never raises. On success the dict has `"ok": True` plus the data; on failure it is `{"ok": False, "error": "..."}`. `python3 -m src.lookup "Kendrick Lamar" --city "Los Angeles"` runs all three in parallel.

| File | Function | What it does |
|---|---|---|
| `src/spotify.py` | `artist_with_top_tracks(name)` | Client-credentials auth (no user login). Finds the artist, preferring an exact name match, and returns their top tracks. |
| `src/concerts.py` | `get_events(artist, city=, state=, postal_code=)` | SeatGeek events. Resolves the artist to a SeatGeek performer ID and queries by that ID. Falls back to a text search, filtered to events naming the artist, only if no performer matches. |
| `src/setlists.py` | `setlist_with_links(artist)` | Most recent setlist.fm setlist with at least 5 songs. Each song is matched to a Spotify track, and covers are searched under the original artist. Falls back to Spotify playlists named after the artist if there's no setlist, setlist.fm fails, or fewer than 3 songs match. |

**Error handling** (`src/tool_utils.py`):
- Every request has a timeout of (5s connect, 15s read), and the whole lookup has a 60s deadline, so a hung tool is reported as timed out.
- Expected failures (missing key, 401/403, 429, timeouts, non-JSON) become a `ToolError` with a readable message. The `@tool_result` wrapper also catches anything unexpected.
- Error messages never include `requests` exception text, because it can contain the request URL, and SeatGeek's key is in the URL.
- No automatic waiting on 429s: spotipy's retries are turned off, so a rate limit returns at once instead of freezing the app. setlist.fm calls are spaced 1s apart and retried once on 429.

**API limits found while building this (2026-11-15):**
- Spotify (development-mode app): `GET /artists/{id}/top-tracks` returns 403, search accepts `limit` up to 10, and artist objects have no genres or popularity. `top_tracks` tries the endpoint once, then uses a track search for `artist:"<name>"` filtered to the artist's ID.
- SeatGeek: needs the client ID, not the 64-character secret (which gives 403). Big touring acts often have 0 upcoming events listed. Some listings carry placeholder dates years ahead (2031, 2032), so only the next 365 days are requested. Performer names are matched ignoring accents and "&" vs "and" (SeatGeek lists Tiësto as "Tiesto"). Across the 54 artists the 11 profiles recommend, 14 have shows in the next year. `SEATGEEK_MOCK=1` returns clearly labeled sample events without calling the API.

### Orchestration (Phase 4)

| File | What it does |
|---|---|
| `src/pipeline.py` | Fixed path: rank every artist for the profile, then go down the ranking calling `get_events`. An artist with no shows (or a failed lookup) is skipped and the next one is tried, until 3 artists with shows are found or 10 have been checked. Spotify and setlist lookups then run in parallel for the kept artists. If nobody has shows, the top 3 are shown anyway with a note. `run_report()` is the shared entry point for the CLI and the web app. |
| `src/agent.py` | Gemini (`GEMINI_MODEL`, set in `.env` or defaulting to `gemini-3.5-flash` in `src/config.py`) with four tools: `recommend_artists_for_profile`, `find_concerts`, `get_setlist`, `get_top_tracks`. Automatic function calling is off; `run_agent()` runs the loop itself (max 15 model turns), so every step is logged to `logs/agent_traces.md`. Each Gemini request times out after 60 s. If the model is overloaded (503) or times out (504), the rest of the run switches to `GEMINI_FALLBACK_MODEL`, and the switch is noted in the trace and in the app. |
| `src/alerts.py` | Remembers which events each profile has already been shown (`data/alerts_seen.json`, git-ignored) and reports only new ones. The first check for a profile reports every listed show. `python3 -m src.alerts hip_hop_head --city "Los Angeles"` runs the check on its own; `--reset` forgets a profile's history. |

**Location search.** SeatGeek's city filter only matches venues in that exact city, so a "Los Angeles" search misses venues in Inglewood and Pasadena. `run_report()` also accepts `postal_code` and `range_mi` (default 50, max 200), which uses SeatGeek's ZIP code + radius search instead. With `pop_happy`, "Los Angeles, CA" found no shows for Olivia Rodrigo or Harry Styles, while ZIP 90012 within 30 miles found both (Intuit Dome in Inglewood and the Rose Bowl in Pasadena). The agent's `find_concerts` tool still searches by city only.

**Gemini overload (2026-11-17).** `gemini-3.5-flash` returned `503 UNAVAILABLE` ("high demand") or hung until a 504 for every request, which froze the app with no timeout. That led to the per-request timeout, the fallback model and the `GEMINI_MODEL` setting. Failed agent runs are also no longer cached, so a retry makes a fresh call.

**Pipeline vs agent** (`festival_edm`, no city, 2026-11-15): both returned Alesso, Tiësto and James Hype after skipping the same artists. The pipeline made 7 SeatGeek checks and took about 10s. The agent made 18 tool calls and took about 43s, because it checked artists in batches of five and so looked at ranks 8 to 10 after 3 artists with shows had already been found.

"Resale link" is the SeatGeek event page, since SeatGeek is a resale marketplace. A festival or co-headline event can carry another act's name in its URL (Alesso's Dec 31 show is listed under Post Malone) because SeatGeek lists every performer on the bill.

### Web app (Phase 6)

`streamlit run app.py`. Pick a taste profile, choose where to search, then press **Find concerts**. **ZIP code + radius** (the default) includes nearby cities; **City name** matches only venues in that exact city. Each recommended artist gets a card showing why they match, their upcoming shows with SeatGeek ticket links, a Spotify button and top tracks, and their recent setlist. Artists that were passed over are listed in a collapsed "Why … were skipped" section. The **Top artists** and **Top songs** tabs make no API calls, so they load instantly.

- **Demo mode** turns on automatically when the keys aren't set. Sample shows are labeled, and alerts aren't recorded.
- **Gemini toggle** runs the agent instead of the fixed pipeline (about 45 s). It's disabled for ZIP code searches.
- Live results are cached for 15 minutes, so changing tabs doesn't call the APIs again.

### Tests

127 tests, none of which use the network: `test_recommender.py` and `test_data.py` (scoring and dataset), `test_artists.py` (ranking and profiles), `test_tools.py` (fallbacks, status codes, key redaction, 429 retry, a hung tool), `test_phase4.py` (pipeline fallbacks, alerts, the agent loop with a scripted fake Gemini client), `test_guardrails.py` (every rejection message, ZIP code checks and search, drop-and-backfill, Spotify down, CLI exit code), and `test_app.py` (the Streamlit app driven in demo mode, with city and ZIP code searches). `test_phase4.py` also covers the Gemini fallback model.

---

## Findings from the original VibeMatcher project

These experiments ran on VibeMatcher's original 23-song catalog, before the Kaggle dataset replaced it. Detailed write-ups are in the git history (commit `28f302e`) and in [model_card.md](model_card.md).

- **Weight changes barely mattered.** Moving the genre weight between 0.10 and 0.40, removing tempo and valence, or halving energy never changed any profile's #1 song. Only `pop_happy`'s #3–#5 reshuffled. With 23 songs there were few alternatives to rank, so this said more about the catalog than about the weights.
- **Stress tests showed silent failures.** Twelve adversarial profiles showed that wrong-case labels (`"Lofi"`), unknown labels (`"k-pop"`), typo'd keys (`"enrgy"`) and an empty profile all ran without warning and gave degraded results. A genre-only profile produced four-way ties at 1.00, and a non-numeric value crashed the program. These findings led directly to Concert Finder's input guardrails.
- **Bias.** The original catalog was tiny and uneven (14 of 17 genres had one song), so listeners with common tastes got full lists and everyone else got filler, with nothing in the output saying why. The 3,042-song catalog fixes the size problem (at most 30 songs per genre), but some biases remain. Genres and moods are still a fixed vocabulary taken from Spotify. Moods come from my own valence and energy cut points. The catalog only includes songs with popularity of at least 40, so niche artists are under-represented. And SeatGeek coverage favors big North American acts, so some profiles (e.g. `hip_hop_head` above) find no shows at all.

## Reflection on AI Collaboration and System Design

**How I used AI.** I used an AI coding assistant (Claude Code) throughout development, in three main ways:

- **Prompting for design.** I described what I wanted the platform to do and asked for options, then picked the ones that fit. For example, when results kept showing artists with no shows near me, the assistant checked which profiles had any SeatGeek shows at all. It found that the city filter only matched exact city names and suggested searching by ZIP code and radius instead.
- **Debugging.** When the web app kept timing out in Gemini mode, the assistant tested each service separately. SeatGeek answered in under a second, but Gemini returned `503 UNAVAILABLE` ("high demand") or hung until a 504. That showed the problem was Google's overloaded model, not my code, and that the app had no timeout to recover from it.
- **Documentation.** I used it to condense the VibeMatcher model card for Concert Finder, update this README, and draw the [architecture diagram](docs/architecture.md).

**A suggestion I accepted: the Gemini timeout fix.** The assistant added a 60-second timeout to every Gemini request, a fallback model for when the main one is overloaded, and a change so failed runs aren't cached. Before, one stuck request froze the app, and pressing the button again replayed the cached failure for 15 minutes. I kept this because it fixed a real problem I could see. A new test checks the fallback. I also accepted the ZIP code + radius search, which is now the app's default.

**A suggestion I rejected and revised: the model choice.** The first fix switched to a backup model automatically, but only after the main model failed, so the app still waited up to 60 seconds on every run while Gemini was overloaded. I stopped that approach and asked to choose the model myself. Now `GEMINI_MODEL` can be set in `.env`, so I can point the agent straight at a model that's working. The automatic fallback is still there as a safety net, but I'm in control of which model runs.

**Suggestions I chose not to implement.** Some suggestions were too complicated, and I didn't fully understand how they worked. I chose not to add them. If I can't explain how a part of my system works, I can't debug it or defend it, so I kept the design to pieces I understand.

**What this taught me about system design.** AI was most useful when I gave it a specific problem and checked its answer against something real: a test, a live API call, or the code itself. The decisions about what the platform should do, and how much complexity it was worth, stayed with me.

## Limitations, risks and reflection

See [model_card.md](model_card.md) for limitations, risks, intended use and the full reflection.
