# AI Interactions Log

> **Stretch features only.** Only fill in the sections that apply to stretch features you attempted. If you did not attempt a stretch feature, leave its section blank or delete it. This file is not required for the core project.

---

## Running Log: AI Suggestions (Accepted / Rejected / Revised)

| # | Phase | AI suggestion | Decision | Reason |
|---|-------|---------------|----------|--------|
| 1 | 0 | Use the `google-genai` SDK for Gemini | Accepted | It is the current SDK; installed 3.2.0 and a test call worked |
| 2 | 0 | Spotify Redirect URI `http://127.0.0.1:8888/callback`, with only **Web API** checked | Accepted | Spotify rejects `localhost`; the project only needs search, not playback or mobile SDKs |
| 3 | 0 | Spotify test snippet using `SpotifyClientCredentials()` with no arguments | Revised | It reads `SPOTIPY_*` env vars, but `.env` uses `SPOTIFY_*`, and it doesn't load `.env`. Changed to pass `client_id`/`client_secret` explicitly after `load_dotenv(".env")` |
| 4 | 0 | Test Gemini with `gemini-2.5-flash` / `gemini-2.0-flash` | Rejected | Both returned 404 (retired). Listed available models and switched to `gemini-3.5-flash`, which returned `ok` |
| 5 | 0 | Error message suggested `gemini-3.8-flash` | Rejected | It was not in my account's model list; used `gemini-3.5-flash` instead |
| 6 | 0 | Sketch of `config.py` with a `# ...etc` placeholder | Revised | Review found a trailing comma making `GEMINI_MODEL` a tuple, and only 2 of 6 keys loaded. Fixed the comma, loaded all keys, and anchored `load_dotenv` to the project's `.env` path |
| 7 | 0 | Move `.env` into the project folder and add `.env` / `.cache` to `.gitignore` | Accepted | `.env` was in the outer repo and not ignored, so keys could have been committed. Verified with `git check-ignore` |
| 8 | 0 | Develop Ticketmaster against mock data (`get_events(artist)`) while the key is pending | Accepted | Approval is outside my control; the mock lets other phases proceed |
| 9 | 0 | Use tickets.dev instead of the official Ticketmaster portal | Rejected (AI advised against) | Unverified third-party site; the official portal is developer.ticketmaster.com and issues the real key |
| 10 | 0 | Spotify search call as the Phase 0 check | Blocked, then resolved in Phase 2 | Credentials are valid but the API returned 403: the app owner needs an active Premium subscription. Paused; decide on Premium vs. Kaggle-only data. Resolved in Phase 2 (row 14) |
| 11 | 0 | Put a separate Gemini key in this project instead of reusing an old one | Accepted | Separate keys can be revoked independently and don't share quota |
| 12 | 0 | setlist.fm test call that "timed out" | Diagnosed | Not an API problem: `curl` returned 200 in 0.4s. Slow `.venv` file loads made `import requests` take ~2 min. Second run: 200 in 1.3s |
| 13 | 2 | After I switched from Ticketmaster to SeatGeek, rename `TICKETMASTER_API_KEY` to `SEATGEEK_API_KEY` in `config.py`, `.env.example` and the docs | Accepted | My Ticketmaster developer account was never approved, so I moved to SeatGeek's API. I had already renamed the key in `.env`, but `config.py` still read the old name and would have loaded `None`. Rows 8 and 9 are kept as a record; the mock `get_events(artist)` plan carries over to SeatGeek |
| 14 | 2 | Keep the Spotify integration rather than relying on the Kaggle data alone | Accepted | I got access to a Spotify Premium account, which cleared the 403 from row 10, and Spotify API calls now work |
| 15 | 3 | Get top tracks from Spotify's `/artists/{id}/top-tracks` endpoint | Revised | A live test returned 403 for this development-mode app. Kept one attempt, then fall back to a track search for `artist:"<name>"` filtered by artist ID. Also found that search rejects `limit` above 10 |
| 16 | 3 | Query SeatGeek by performer ID instead of free text (the SeatGeek version of "attraction ID") | Accepted | `q=` search is fuzzy and returns other acts' events; performer ID only returns the artist's shows. Text search is kept as a fallback, filtered to events naming the artist |
| 17 | 3 | The SeatGeek key returns 403 "Invalid client credentials" | Resolved | The stored value had the format of a SeatGeek client secret, not a client ID. I put the real client ID in `.env` as `SEATGEEK_CLIENT_ID`, and `config.py` now reads that name (the old `SEATGEEK_API_KEY` still works). Garth Brooks returned real shows matched by performer ID. Also added an opt-in `SEATGEEK_MOCK=1` (row 8's mock plan) |
| 21 | 3 | SeatGeek live results: filter by date and tighten the text-search fallback | Accepted | A past show (Oct 21) came back, so requests now ask for future dates only. Text search for Coldplay returned "Candlelight" tribute shows, so the fallback now requires the artist in the performer list, not just the title |
| 22 | 3 | Check SeatGeek coverage for every artist the 11 profiles recommend, since the goal is alerting on upcoming shows | Accepted | 16 of 54 had shows, but 3 were placeholder listings dated 2031–2032 (now excluded by a 12-month window) and Tiësto was missed because SeatGeek spells it "Tiesto" (now matched accent-insensitively). After the fixes: 14 of 54 |
| 18 | 3 | Playlist fallback for setlists: take Spotify's top playlist results | Revised | Live test for an obscure artist returned unrelated Deftones and loathe playlists. Now only playlists whose name contains the artist are kept |
| 19 | 3 | Space setlist.fm requests 0.6s apart (its documented ~2 req/s) | Revised | Still got a 429 live. Moved to 1s spacing with one retry after 2s |
| 20 | 3 | Resale search as a separate Gemini call with only `google_search` | Built, then removed | This key returns 429 RESOURCE_EXHAUSTED for grounded calls (plain calls work), so I dropped the resale search from Phase 3 rather than ship a tool that always fails |

**Still open:** Nothing. Spotify works with a Premium account (row 14), and SeatGeek replaced Ticketmaster after the Ticketmaster developer account was never approved (row 13). Later phases will link to `logs/agent_traces.md`.

---

## Agentic Workflow (SF8)

> Document your experience using an AI agent (e.g., Cursor Agent, Claude, Copilot) to make multi-step changes autonomously.

**What task did you give the agent?**

<!-- Describe the goal you asked the agent to accomplish -->

**Prompts used:**

<!-- Paste the key prompts you gave the agent -->

**What did the agent generate or change?**

<!-- List the files edited, code generated, or commands run -->

**What did you verify or fix manually?**

<!-- Describe anything the agent got wrong or that required human review -->

---

## Design Pattern (SF10)

> Document how AI helped you choose or implement a design pattern.

**Which design pattern did you use?**

<!-- e.g., Strategy, Factory, Observer, etc. -->

**How did AI help you brainstorm or implement it?**

<!-- Describe the conversation or suggestions that led to your decision -->

**How does the pattern appear in your final code?**

<!-- Point to the relevant class or method -->
