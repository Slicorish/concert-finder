# 🎵 Concert Finder

**Tell it your music taste, get artists you'd like who are touring near you, with tickets, top tracks and their latest setlist.**

Concert Finder is my final project for CodePath's AI110 (Applied AI) course. It extends my earlier [VibeMatcher](https://github.com/Slicorish/vibematcher-music-recommender) recommender into a multi-tool AI pipeline: it scores 3,042 real Spotify songs against a taste profile, ranks artists, then calls SeatGeek, Spotify and setlist.fm to build a concert plan. An optional Gemini agent can decide the tool calls on its own.

![Concert Finder web app in demo mode](docs/concert-finder.jpg)

## What it does

- **Explainable recommendations.** Every artist comes with the song that matched and a score breakdown (genre, mood, energy, valence…), not a black box.
- **Live concert data.** Upcoming shows by ZIP code + radius or city, with SeatGeek ticket links, Spotify top tracks, and the most recent setlist.
- **Agentic mode.** A Gemini agent with four typed tools plans its own calls, skips artists with no shows, and logs its full reasoning trace ([logs/agent_traces.md](music_recommender_startercode/logs/agent_traces.md)).
- **Guardrails and reliability.** Profile validation before any API call, a Spotify identity check on every artist shown, timeouts and a fallback model, and new-show alerts.
- **Tested.** 127 offline tests plus an evaluation script that runs against sample or live data.

## Tech stack

Python · Streamlit · Google Gemini (`google-genai`, function calling) · Spotify API (`spotipy`) · SeatGeek API · setlist.fm API · pandas · pytest · Mermaid ([architecture diagram](music_recommender_startercode/docs/architecture.md))

## How I used Claude Code

I used Claude Code throughout development as a pair programmer, while keeping the design decisions myself:

- **Design:** when results kept showing artists with no nearby shows, it checked which profiles had any SeatGeek shows and found the city filter only matched exact names. Its suggestion, ZIP code + radius search, became the app's default.
- **Debugging:** when the app timed out in Gemini mode, it tested each service on its own and traced the problem to Gemini returning 503s, not my code. I kept its fix: a 60-second timeout, a fallback model, and not caching failed runs.
- **Pushing back:** I rejected its first fallback design because it still waited 60 seconds on every run, and made the model configurable instead. I left out suggestions I couldn't fully explain, because I can't debug or defend code I don't understand.
- **Docs:** condensing the model card, updating the README, and drawing the architecture diagram.

More detail is in the [full README](music_recommender_startercode/README.md#reflection-on-ai-collaboration-and-system-design) and [ai_interactions.md](music_recommender_startercode/ai_interactions.md).

## Run it

```bash
cd music_recommender_startercode
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py                       # web app (demo mode works with no API keys)
python3 -m src.main festival_edm --demo    # CLI with sample data
python3 -m pytest                          # 127 tests, no network needed
```

API keys (Spotify, SeatGeek, setlist.fm, Gemini) are optional; see the [full README](music_recommender_startercode/README.md) for setup, sample output, evaluation results and the [model card](music_recommender_startercode/model_card.md).
