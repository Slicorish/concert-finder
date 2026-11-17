# 🎧 Model Card: Concert Finder (built on VibeMatcher 1.0)

## 1. Model Name

**Concert Finder**: a content-based artist recommender that finds upcoming concerts and recent setlists. It extends **VibeMatcher 1.0**, a weighted-score song recommender that ran on a 23-song catalog.

---

## 2. Intended Use

You pick a taste profile (a favorite genre and mood, plus targets for traits such as energy, valence and tempo) and, optionally, a city. Concert Finder ranks artists from a 3,042-song catalog and, for the top 3 artists who have upcoming shows, returns:

- why the artist matches (their best-matching song and its score breakdown)
- upcoming shows with SeatGeek ticket links
- a Spotify link and top tracks
- the most recent setlist from setlist.fm, with Spotify links for each song
- alerts for shows that weren't listed the last time the profile was checked

It runs as a CLI or a Streamlit web app. A demo mode uses labeled sample data and needs no API keys.

**Assumptions.** Taste can be described as one fixed profile, and genre and mood must come from the catalog's vocabulary (the guardrails enforce this). The system doesn't learn from listening history, skips or other users.

**Not intended for:** buying decisions without checking the ticket site (SeatGeek is a resale marketplace and listings change daily), finding niche or local artists (see Limitations), or serving as a general-purpose music chatbot.

---

## 3. How the Model Works

**Song scoring (from VibeMatcher).** Each song has 11 traits. Genre and mood earn full credit for a match and half credit for a related value (for example deep house ~ edm, or sad ~ melancholic). Numeric traits score `1 − |song − target| / range`, so songs close to the target score highest. The weights sum to 1:

| genre | mood | energy | valence | speechiness | acousticness | instrumentalness | danceability | tempo | popularity | duration |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.20 | 0.20 | 0.15 | 0.08 | 0.08 | 0.07 | 0.07 | 0.04 | 0.04 | 0.04 | 0.03 |

**Artist ranking.** Songs are grouped by primary artist, and an artist's score is their best song's score (ties broken by mean song score, then name). "Best" beat "mean" because "mean" mostly rewarded artists with only one song in the catalog (43 of 55 picks vs 20 for "best").

**Pipeline.** The fixed pipeline walks down the artist ranking and checks SeatGeek for shows. An artist with no shows is skipped and the next one is tried, until 3 artists with shows are found or 10 have been checked. Spotify and setlist.fm lookups then run in parallel. If nobody has shows, the top 3 are shown anyway with a note.

**Agent mode (optional).** A Gemini model (`gemini-3.5-flash`) does the same job but chooses which tools to call and in what order. The loop is capped at 15 model turns, and every step is logged to `logs/agent_traces.md`.

**Guardrails.**
- *Input:* `validate_profile()` rejects unknown genres, moods or keys (with "Did you mean...?" suggestions), out-of-range or non-numeric values, and missing required keys, before any API call is made.
- *Output:* `check_spotify()` drops any artist whose Spotify result isn't an exact name match and moves the next-ranked artist up to replace them.
- *Tools:* every API call has a timeout, returns a dict instead of raising, and never leaks API keys in error messages.

---

## 4. Data

**Catalog:** `data/songs.csv`, 3,042 songs (104 genres, 1,941 artists), built by `scripts/build_songs_csv.py` from the Kaggle [Spotify Tracks Dataset](https://www.kaggle.com/datasets/maharshipandya/spotify-tracks-dataset) (114k tracks, BSD license). Songs need popularity of at least 40, with at most 3 songs per artist and 30 per genre. Non-music genres and mood-like playlists (comedy, kids, happy, sad, ...) were dropped.

**Mood** isn't in the source data. It is derived from valence and energy on a 3x3 grid (for example, high energy + low valence = aggressive), producing 9 moods. The cut points are my own choice, so mood is a coarse label.

**Live data:** Spotify (artist identity, top tracks), SeatGeek (upcoming shows, next 365 days only), setlist.fm (recent setlists).

**Profiles:** 11 in `src/profiles.py`, covering hip hop, pop, edm, metal, country, reggaeton, dancehall, soul and more.

**Compared to VibeMatcher:** the original catalog had 23 hand-written songs across 17 genres, and 14 of those genres had one song each. The numbers were estimates, not real audio features.

**What's missing:** no release year, language or lyrics. No lofi genre (`study` is the closest). Spotify's `r&b` label mostly holds oldies and drill, so modern R&B is reached through `soul`.

---

## 5. Strengths

- **Explainable picks.** Every artist comes with the song that earned their rank and a per-trait breakdown ("genre match (metal) +0.20; mood match (aggressive) +0.20; ...").
- **Useful output, not just a list.** The pipeline skips artists without shows, so `festival_edm` returned Alesso, Tiësto and James Hype after skipping four artists with no shows in the next year.
- **Fails loudly instead of silently.** The VibeMatcher typos that ran without warning (`"Lofi"`, `"enrgy"`, `"k-pop"`) are now rejected with a clear message.
- **Catches wrong artists.** In a live run, Spotify's closest match for "Magn Us" was *Magnus Ferrell*. The output guardrail dropped it instead of showing the wrong artist's link.
- **Reliable under failure.** Rate limits, timeouts and missing keys produce readable errors, and the app keeps working in demo mode.
- **Profiles are distinct.** A test checks that no two profiles share more than one top artist.

---

## 6. Limitations and Bias

1. **Popularity and region bias.** The catalog keeps only songs with popularity of at least 40, and SeatGeek mostly covers large North American acts. Niche and international artists are under-represented, and some profiles find no shows at all: none of `hip_hop_head`'s top 10 artists had SeatGeek shows in the next year.
2. **Genre and mood still dominate (40% of the score).** Staying in the user's stated genre is the safest way to rank high. There is no diversity or novelty term, so results rarely leave the declared taste.
3. **Mood is my own label.** It comes from Spotify's valence and energy estimates with cut points I chose, so it can mislabel songs (no hip hop song in the catalog is tagged aggressive).
4. **Related-group credit is hand-coded.** `RELATED_GENRES` and `RELATED_MOODS` decide which near-misses get partial credit, so some genres get a soft landing and others don't.
5. **"Best song" ranking can mislead.** An artist can rank highly on one song that's unusual for them. Showing the matching song makes this visible but doesn't fix it.
6. **Agent output is less guarded.** In `--agent` mode the final answer is free text from Gemini and isn't filtered by the Spotify identity check.
7. **Link checks are shallow.** The evaluation confirms links are well formed and came from the API, but doesn't open them. SeatGeek sometimes lists a show under another act on the bill (Alesso's Dec 31 show is listed under Post Malone).

---

## 7. Evaluation

**Automated tests.** 122 tests, none using the network, cover scoring, the dataset, artist ranking, tool fallbacks (status codes, key redaction, 429 retry, a hung tool), the pipeline and agent loop (with a scripted fake Gemini client), every guardrail message, and the Streamlit app in demo mode.

**Evaluation script.** `python3 -m src.evaluate` runs 4 profiles through the full pipeline and checks 5 things for each (valid profile, artists found, events returned, links well formed, every artist verified on Spotify), then runs 12 guardrail cases.

- Live run (2026-11-15): **31/32 checks passed.** The one failure is real: `hip_hop_head` found no SeatGeek shows, so the pipeline fell back to its top 3 artists without concerts.
- Offline run with sample data: 32/32.

**Pipeline vs agent** (`festival_edm`, 2026-11-15). Both returned the same 3 artists. The pipeline made 7 SeatGeek checks in about 10 s. The agent made 18 tool calls in about 43 s, because it checked artists in batches of five.

**Lessons carried over from VibeMatcher.** On the 23-song catalog I ran 3 realistic profiles and 12 adversarial ones:
- Realistic profiles put an exact genre-and-mood match first (0.99 to 1.00), then moved outward through related genres.
- Changing weights (genre from 0.10 to 0.40, removing tempo and valence) never changed any profile's #1 song. With only 23 songs, there wasn't much to rank.
- Wrong-case labels, unknown labels, typo'd keys and an empty profile all ran without warning and gave worse results. A genre-only profile produced four-way ties at 1.00, and `"energy": "high"` crashed. These findings became Concert Finder's input guardrails.

---

## 8. Future Work

- **Ticket and resale price tracker.** Let users favorite a suggested concert, then track its ticket and resale prices over time. The platform would alert them when prices drop and suggest the best time to buy, based on how the price has moved so far. This would extend the existing new-show alerts (`src/alerts.py`), which already remember what each profile has seen.
- **Diversity.** Re-rank so no more than 2 of the top results share a genre, and lower the combined 40% genre and mood weight so adjacent styles surface more often.
- **Wider concert coverage.** Add a second event source (for example, Bandsintown or Songkick) to cover artists and regions SeatGeek misses, and widen the catalog beyond popularity 40.
- **Learned similarity.** Replace the hand-made related groups with similarity learned from the data, and use measured mood instead of fixed cut points.
- **Better explanations.** Say why an artist *didn't* match ("energy far from target"), not just why they did.
- **Guard the agent too.** Run the Spotify identity check on the agent's final answer, and check that ticket links actually resolve.
- **Richer tastes.** Allow several favorite genres or moods, location-based defaults, and learning from which shows a user clicks or saves.

---

## 9. Personal Reflection

**What I learned.** I learned how complex the logic for recommender systems actually is. I don't think it's something I had taken into account before, especially the layer where the system learns from other users' behavior and preferences. I also learned more about the mathematical operations and algorithms that go into analyzing and computing recommendations.

**Interesting discoveries.** I took an AI cohort class and we covered decision matrices for making efficient, accurate decisions with logic. I found it interesting and cool that the same decision-matrix concept can be applied in this project as well.

**What changed my thinking.** I have a more thorough understanding of how music recommendation works, and a lot more appreciation for the developers who came up with these systems and algorithms lol. I've also realized that recommendations can be simple or complex, but when you boil it down it's essentially mathematical algorithms.

**Building Concert Finder.** Turning VibeMatcher into Concert Finder taught me that the scoring math was the easy part. Most of the work went into dealing with real data and real APIs. I had to switch from Ticketmaster to SeatGeek, I found that Spotify's development mode blocks the top-tracks endpoint, and I learned that a lot of big touring artists have no shows listed at all. A recommendation is only useful if the user can actually do something with it, which is why the pipeline skips artists without upcoming shows instead of just showing the top 3.

**Guardrails matter more than I expected.** The silent failures I found in VibeMatcher (typos and wrong capitalization running without any warning) shaped how I built Concert Finder. The output check also caught a real mistake during a live run, when Spotify matched "Magn Us" to a completely different artist. Without that check, the app would have confidently shown the wrong person's link.

**Pipeline vs agent.** Building both a fixed pipeline and a Gemini agent showed me that an AI agent isn't automatically better. Both found the same artists, but the agent made 18 tool calls, while the pipeline needed only 7 SeatGeek checks. The agent also took about 43 seconds instead of 10. The agent is more flexible, but for a task with clear steps, the fixed pipeline was faster and easier to test.
