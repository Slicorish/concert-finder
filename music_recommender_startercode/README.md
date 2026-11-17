# 🎵 Music Recommender Simulation to Final Project Extension

## Project Summary

In this project you will build and explain a small music recommender system.

Your goal is to:

- Represent songs and a user "taste profile" as data
- Design a scoring rule that turns that data into recommendations
- Evaluate what your system gets right and wrong
- Reflect on how this mirrors real world AI recommenders

Replace this paragraph with your own summary of what your version does.

---

## How The System Works

Real-world recommenders like Spotify's and YouTube's run a multi-stage pipeline: collaborative filtering and embedding millions of songs to a few hundred,which is a learned ranking model that predicts engagement (plays, skips, saves), with a final stage that adds diversity and context. Their weights are learned from huge amounts of user behavior, so they adapt over time and can surface unexpected picks. My algorithm is a content-based baseline. It scores each song by how close its energy, valence, mood and other attributes are to the user's stated preferences, using hand-picked weights, and then ranks the scores. That makes it fully explainable, but it ignores popularity, context, and other users' behavior. 

Written for: your README, for classmates and graders reading about your project.

---

This recommender is a content-based system that suggests songs by comparing each song's attributes to a user's stated taste profile. Each song is described by its genre, mood, energy, valence, acousticness, danceability and tempo, and the user profile stores a favorite genre, a favorite mood, and a target value for each numeric feature. To score a song, the system measures how close each numeric feature is to the user's target using `1 − |song value − target value|`. This rewards songs that match the user's preference rather than songs that simply have higher or lower values. Genre and mood each earn full credit for a match and none otherwise. These results are combined in a weighted sum, with energy (0.30) and valence (0.25) weighted most heavily because they are the two most independent audio dimensions in the dataset, followed by mood (0.20), acousticness (0.10), and genre, danceability and tempo (0.05 each). The weights add up to 1, so every song gets a score between 0 and 1. To make a recommendation, the system scores every song in the catalog, sorts them from highest to lowest, and returns the top *k* along with a short explanation of which features drove each score. Because the weights are hand-chosen and the system uses only song attributes, it is transparent and works for brand-new songs, but it can't learn from listening behavior, account for popularity or context, or add variety the way large-scale streaming recommenders do.

Some prompts to answer:

- What features does each `Song` use in your system
  - For example: genre, mood, energy, tempo
- What information does your `UserProfile` store
- How does your `Recommender` compute a score for each song
- How do you choose which songs to recommend

You can include a simple diagram or bullet list if helpful.

Each Song in my system has ten fields, but only seven of them go into the score. The id, title and artist are used only to display results. Genre and mood are categorical features, scored as a match or no match. Energy, valence, acousticness, danceability and tempo are numeric features, scored by how close they are to the user's target. Tempo is first rescaled to a 0–1 range with (bpm − 60) / 92. Energy and valence matter most because they are the two mostly independent audio axes in the data, and together they carry 55% of the score.

The UserProfile currently stores a favorite genre, a favorite mood, a target energy and a boolean for whether the user likes acoustic music. That isn't enough for the scoring rule, which needs a target for every scored feature. I would expand it to add target valence, target danceability and target tempo, and replace the acoustic boolean with a target acousticness value. The profile holds stated preferences only, so it doesn't learn from skips or replays.

The Recommender scores each song by comparing it to the profile. For every numeric feature it computes closeness as 1 − |song value − target value|, so a song scores best when it sits near the user's target rather than when its value is high or low. For genre and mood it awards a 1 for a match and a 0 otherwise. The final score is the weighted sum of these results: energy 0.30, valence 0.25, mood 0.20, acousticness 0.10, and genre, danceability and tempo 0.05 each. The weights add up to 1, so every score falls between 0 and 1. The scoring function also returns short reasons, such as "energy within 0.02 of target", which feed the explanation shown with each recommendation.

To choose which songs to recommend, the system runs the scoring rule on every song in the catalog, sorts the songs from highest to lowest score, and returns the top k (five by default) along with their scores and explanations. Extra rules, such as excluding songs the user has already heard or penalizing repeated artists, would also go into this ranking step.

### Additions Beyond the Original Recipe

The recipe above was my original design. After writing it, I chose to extend the system with four more song features that the recipe did not include: `speechiness`, `instrumentalness`, `popularity` and `duration_sec`. I added them to `data/songs.csv`, to the `Song` class, and to the scoring in `src/recommender.py`, and both taste profiles in `src/main.py` set a target for each one. These additions were my own decision and go beyond the starter recipe, so the weights and descriptions in the paragraphs above are out of date for the current code.

- `speechiness` (0–1) captures how much of a track is spoken word, which helps separate hip hop from other genres.
- `instrumentalness` (0–1) captures how little vocal content a track has, which separates lofi, ambient and classical from vocal music.
- `popularity` (0–100) lets a profile prefer mainstream or niche songs.
- `duration_sec` lets a profile prefer shorter or longer tracks.

Adding them meant rebalancing the weights. The current values, which still sum to 1, are genre 0.20, mood 0.20, energy 0.15, valence 0.08, speechiness 0.08, acousticness 0.07, instrumentalness 0.07, danceability 0.04, tempo 0.04, popularity 0.04 and duration 0.03. Because tempo, popularity and duration are not on a 0–1 scale, their difference from the target is divided by a fixed range (100 BPM, 100 points and 300 seconds) before being turned into a closeness score.

---

## Documented Biases (as of Step 2)
The system has several potential biases that come from its dataset and its design. The 10-song dataset is imbalanced: lofi and pop have several songs, while most genres and moods appear only once, so users who like common genres get more matches than users who like rare ones. The dataset also has no classical, hip-hop, country, metal or non-English music, no songs that are both low in energy and low in valence, and a narrow valence range (0.48–0.84), so some tastes have no good match and the system will still return a confident-looking result. Two artists appear twice, and without a diversity rule one artist could dominate the top results. With so few songs, rankings below the top few are mostly noise. The design adds its own biases. Moods and genres are a fixed vocabulary chosen by the dataset's creator and are scored as exact matches, so near-matches like "relaxed" and "chill" get no credit. Energy and valence carry 55% of the score, which pulls every user's results toward one emotional region and under-serves listeners whose taste depends on lyrics, instruments or era. These features also reflect Western pop conventions and may describe other musical traditions poorly. Scoring by closeness to a single target point means a user who likes both very calm and very intense music is matched poorly to both. The weights are hand-picked and unvalidated, and the profile captures only what users say they like, not what they actually listen to. The main mitigations are to add more songs from underrepresented genres and moods, give partial credit to related moods and genres, penalize repeated artists, and test a profile for every genre and mood to confirm whether users with rare tastes receive consistently lower top scores.

## Getting Started

### Setup

1. Create a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Run the app:

```bash
python -m src.main
```

### Running Tests

Run the starter tests with:

```bash
pytest
```

You can add more tests in `tests/test_recommender.py`.

---

## Sample Recommendation Output

Paste a sample of your recommender's output here as a text block so a reader can see what it produces:

```
# e.g.:
# User profile: genre=indie, mood=chill, energy=low
# Recommendations:
#   1. ...
#   2. ...
#   3. ...
```

TOP 5 RECOMMENDATIONS  (23 songs scanned)
Profile: lofi / focused
============================================================
────────────────────────────────────────────────────────────
#1  Focus Flow
    LoRoom · lofi · focused
    Score: 0.99 / 1.00  ████████████████████
    Why:
      • genre match (lofi) +0.20
      • mood match (focused) +0.20
      • energy close to target +0.15
      • valence close to target +0.08
      • acousticness close to target +0.07
      • danceability close to target +0.04
      • tempo_bpm close to target +0.04
      • speechiness close to target +0.08
      • instrumentalness close to target +0.07
      • popularity close to target +0.04
      • duration_sec close to target +0.03
────────────────────────────────────────────────────────────
#2  Midnight Coding
    LoRoom · lofi · chill
    Score: 0.88 / 1.00  ██████████████████░░
    Why:
      • genre match (lofi) +0.20
      • mood related (chill ~ focused) +0.10
      • energy close to target +0.15
      • valence close to target +0.08
      • acousticness close to target +0.07
      • danceability close to target +0.04
      • tempo_bpm close to target +0.04
      • speechiness close to target +0.08
      • instrumentalness close to target +0.07
      • popularity close to target +0.04
      • duration_sec close to target +0.03
────────────────────────────────────────────────────────────
#3  Library Rain
    Paper Lanterns · lofi · chill
    Score: 0.87 / 1.00  █████████████████░░░
    Why:
      • genre match (lofi) +0.20
      • mood related (chill ~ focused) +0.10
      • energy close to target +0.14
      • valence close to target +0.08
      • acousticness close to target +0.06
      • danceability close to target +0.04
      • tempo_bpm close to target +0.04
      • speechiness close to target +0.08
      • instrumentalness close to target +0.07
      • popularity close to target +0.04
      • duration_sec close to target +0.03
────────────────────────────────────────────────────────────
#4  Coffee Shop Stories
    Slow Stereo · jazz · relaxed
    Score: 0.76 / 1.00  ███████████████░░░░░
    Why:
      • genre related (jazz ~ lofi) +0.10
      • mood related (relaxed ~ focused) +0.10
      • energy close to target +0.15
      • valence close to target +0.07
      • acousticness close to target +0.06
      • danceability close to target +0.04
      • tempo_bpm close to target +0.04
      • speechiness close to target +0.08
      • instrumentalness close to target +0.07
      • popularity close to target +0.04
────────────────────────────────────────────────────────────
#5  Spacewalk Thoughts
    Orbit Bloom · ambient · chill
    Score: 0.72 / 1.00  ██████████████░░░░░░
    Why:
      • genre related (ambient ~ lofi) +0.10
      • mood related (chill ~ focused) +0.10
      • energy close to target +0.13
      • valence close to target +0.07
      • acousticness close to target +0.06
      • danceability close to target +0.03
      • tempo_bpm close to target +0.03
      • speechiness close to target +0.08
      • instrumentalness close to target +0.06
      • popularity close to target +0.03
────────────────────────────────────────────────────────────

---

## Experiments You Tried

 The weights in `recommender.py` sum to 1.0, so I tested genre at 0.10 and 0.40 against the current 0.20, which is the equivalent of the original question.

### What happened when I changed the weight on genre?

The #1 song stayed the same for all three profiles at every setting. The only change in which songs made the top 5 came in `pop_happy`:

| Profile | genre = 0.10 | genre = 0.20 (current) | genre = 0.40 |
|---|---|---|---|
| pop_happy #3–#5 | Calle Sol, Gym Hero, Bass Cathedral | Gym Hero, Calle Sol, Bass Cathedral | Gym Hero, Calle Sol, Bass Cathedral |
| pop_happy Gym Hero score | 0.72 | 0.75 | 0.79 |
| late_night_focus Coffee Shop Stories (jazz) | 0.79 | 0.76 | 0.71 |
| hip_hop_head #2–#4 | same order | same order | same order |

- **Lower genre weight (0.10):** The non-pop "energetic" and "euphoric" songs (Calle Sol, Bass Cathedral) climbed above Gym Hero, a pop song with the wrong mood. That is arguably a better fit for a "happy" listener.
- **Higher genre weight (0.40):** Gym Hero stayed ahead and the related-genre jazz song dropped from 0.79 to 0.71, because genre carried more of the score.
- **Hip hop:** This profile barely moved because the catalog has only four hip hop songs, so a heavier genre weight can't change much.

### What happened when I added or removed tempo and valence?

I removed tempo and valence from each profile to see how much they contribute. The top-5 order did not change for any profile, and scores dropped by 0.00 to 0.04 (for example, `pop_happy` Calle Sol 0.66 to 0.62). Without them, `HUMBLE.` and `No Role Modelz` tied at 0.71 for `hip_hop_head`. They carry only 0.12 of weight combined, and songs within a style cluster have similar tempo and valence, so they act mostly as small tiebreakers.

I also halved the energy weight (0.15 to 0.075). The ranking was identical for all three profiles and scores moved by 0.03 or less, because genre, mood and the other numeric traits already correlate with energy.

### How did the system behave for different types of users?

- **Realistic profiles** (`late_night_focus`, `hip_hop_head`, `pop_happy`): The exact genre and mood match ranked first (0.99 to 1.00), followed by related genres. The results matched my intuition.
- **Adversarial profiles** (12 edge cases, detailed below): These exposed silent failures (wrong-case or unknown labels and typo'd keys got no warning), ties (a genre-only profile put four hip hop songs at 1.00), inflated scores for profiles with few features, and no input validation (a non-numeric energy value crashed).

**Overall takeaway:** The rankings are stable under reasonable weight changes. The only place a weight change reshuffled the top 5 was `pop_happy` under a different genre weight. That robustness comes partly from the small 23-song catalog, so these experiments say more about the dataset than about the weights.


# Stress Testing with Diverse Profiles
## Edge Case Testing

I ran 12 adversarial profiles through `recommend_songs` (top 3 shown) to look for unexpected behavior.
"Full" below means the numeric targets from `LATE_NIGHT_FOCUS`.

| # | Profile | Top 3 results (score) | Finding |
|---|---------|-----------------------|---------|
| 1 | Full + `genre: "Lofi"` (capital L), mood focused | Focus Flow (0.79), Midnight Coding (0.68), Library Rain (0.67) | Genre match is case-sensitive, so the genre weight is silently lost. Numeric features hid the problem here. |
| 2 | Full + `genre: "k-pop"`, `mood: "bittersweet"` | Focus Flow (0.59), Midnight Coding (0.58), Library Rain (0.57) | Unknown labels get 0 credit with no warning. Results fall back to numeric features only. |
| 3 | `{"genre": "pop", "enrgy": 0.9}` (typo) | Sunrise City (1.00), Gym Hero (1.00), Rooftop Lights (0.50) | Typo'd key is ignored. Gym Hero (energy 0.93) and Sunrise City tie at a perfect 1.00. |
| 4 | `{}` | Sunrise City (0.00), Midnight Coding (0.00), Storm Runner (0.00) | All scores are 0, so the "ranking" is just CSV order. |
| 5 | `{"genre": "hip hop"}` | Concrete Kingdom (1.00), No Role Modelz (1.00), HUMBLE. (1.00) | Four-way tie, broken by CSV order. |

### Takeaways
- **Silent failures:** wrong-case labels (1), unknown labels (2), typo'd keys (3) and empty profiles (4) all run without errors but give degraded results.
- **Inflated scores:** with few features (3, 5, 10) weights are renormalized, so a match on one or two features reaches 1.00. Scores aren't comparable across profiles with different numbers of features.
- **Ties:** profiles with only categorical keys produce ties broken by CSV order (3, 5).
- **No validation:** out-of-range numbers (9) are accepted and a non-numeric value (12) crashes.
- **Possible fixes:** lowercase and strip categorical inputs, warn on unknown keys and labels, clamp numeric targets to their ranges, and add a secondary tiebreaker such as popularity.

1. wrong_case_genre (genre: "Lofi", mood focused, lofi-style numerics)

Focus Flow (lofi/focused) 0.79
Midnight Coding (lofi/chill) 0.68
Library Rain (lofi/chill) 0.67
Coffee Shop Stories (jazz/relaxed) 0.66
Spacewalk Thoughts (ambient/chill) 0.62

2. unknown_genre_and_mood (k-pop / bittersweet, same numerics)

Focus Flow (lofi/focused) 0.59
Midnight Coding (lofi/chill) 0.58
Library Rain (lofi/chill) 0.57
Coffee Shop Stories (jazz/relaxed) 0.56
Spacewalk Thoughts (ambient/chill) 0.52

3. typo_key ({"genre": "pop", "enrgy": 0.9})

Sunrise City (pop/happy) 1.00
Gym Hero (pop/intense) 1.00
Rooftop Lights (indie pop/happy) 0.50
Midnight Coding (lofi/chill) 0.00
Storm Runner (rock/intense) 0.00

4. empty_profile ({})

Sunrise City (pop/happy) 0.00
Midnight Coding (lofi/chill) 0.00
Storm Runner (rock/intense) 0.00
Library Rain (lofi/chill) 0.00
Gym Hero (pop/intense) 0.00

5. genre_only ({"genre": "hip hop"})

Concrete Kingdom (hip hop/confident) 1.00
No Role Modelz (hip hop/reflective) 1.00
HUMBLE. (hip hop/defiant) 1.00
Ruff Ryders' Anthem (hip hop/aggressive) 1.00
Velvet Hours (r&b/romantic) 0.50


---

## Limitations and Risks

Summarize some limitations of your recommender.

Examples:

- It only works on a tiny catalog
- It does not understand lyrics or language
- It might over favor one genre or mood

You will go deeper on this in your model card.

**explained this in the model card in depth*

---

## Reflection

Read and complete `model_card.md`:

[**Model Card**](model_card.md)

Building this showed me that a recommender turns data into predictions by reducing everything to numbers and comparing them. Each song is a row of traits (genre, mood, energy, tempo and so on), the user is a profile of target values, and the "prediction" is a weighted score of how close each song sits to those targets. The weights are where the real decisions hide. Giving genre and mood 40% of the score, for example, quietly defines what the system thinks "your taste" means.(So essentially a decision matrix) My experiments showed how much the data matters too: changing the genre weight barely reordered the results, mostly because the 23-song catalog left few alternatives to rank. The system also never explains itself beyond the traits I chose to score, so it can look confident (a 1.00) when it has only checked one or two features.

Bias and unfairness start with who and what the data includes. My catalog has 23 songs across 17 genres, but 14 of those genres have a single song and hip hop, lofi and pop have most of the rest, so the system works best for listeners whose taste happens to be well represented. A country, folk or classical listener gets one good match and then filler, while a hip hop listener gets a full list. That is not because the model understands them less, but because the data does. Genres that are missing entirely (K-pop was one I tried) get no credit at all, so those listeners are effectively excluded, and nothing in the output tells them why. The same thing happens with people: my profiles assume a user can name one genre and one mood in exactly the spelling I used, which favors users who fit my assumptions and silently penalizes anyone who types a label I didn't anticipate or whose taste doesn't fit a single genre. This can go wrong in real-world products in a similar way: a small or skewed catalog looks like a working system, so the gaps go unnoticed, and the same patterns snowball once listening data is involved. Popular, well-represented genres get more exposure, which generates more data for them, while niche genres, regional music and the listeners who love them become harder to find and are dropped from what gets recommended. A recommender that never shows a group of users their own music can affect that music's audience, and because the exclusion happens without error messages or complaints, nobody is likely to notice it unless they test for it deliberately.

---

## Dataset (Phase 1)

`data/songs.csv` is generated by `scripts/build_songs_csv.py` from the Kaggle
[Spotify Tracks Dataset](https://www.kaggle.com/datasets/maharshipandya/spotify-tracks-dataset)
(114k tracks, BSD license). See the script's docstring for how to download the raw file
into `data/raw/` (git-ignored) and rebuild.

- **Subsample:** about 3,000 songs. Tracks must have popularity of at least 40, with at most 3 per artist and 30 per genre, most popular first. Popularity stands in for "popular and touring" until the SeatGeek lookup is available.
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

---

## Artist Ranking (Phase 2)

`src/artists.py` turns song scores into artist recommendations. It scores every song with the same rule as `recommend_songs()`, groups the songs by primary artist, gives each artist one score, and keeps the top 3 to 5 artists (5 by default). Each artist is shown with their best 2 songs and the reasons behind those scores.

```bash
python3 -m src.main hip_hop_head --artists   # top 5 artists for a profile
python3 -m src.artists                       # compare ranking rules on every profile
```

**Ranking rule: best song.** I compared two rules on all 11 profiles:

- **best**: the artist's highest song score
- **mean**: the average of all the artist's song scores

| | best | mean |
|---|---|---|
| Picks with only 1 song in the catalog (out of 55) | 20 | 43 |
| Average catalog songs per picked artist | 2.1 | 1.4 |
| Overlap between the two rules' top 5 | 2 to 4 artists per profile | |

"Mean" mostly rewards having fewer songs. The catalog holds at most 3 songs per artist, and an artist's other songs often fall in a different genre or mood, so any artist with more than one song gets pulled down, while a one-song artist's average equals their best. Under "mean", Kendrick Lamar was the only multi-song artist left in hip_hop_head's top 3, and pop_happy's top 5 were all one-song artists. "Best" kept well-known artists with a strong match (Kendrick Lamar, Drake, Maluma, Slipknot, Tiësto, Sean Paul). They are also the artists most likely to be touring, which matters for the SeatGeek step. Ties are broken by mean score, then by name.

The trade-off is that "best" can rank an artist highly on one song that is unusual for them. Showing the matching songs next to each artist makes that visible.

**Profiles.** Eight profiles were added to `src/main.py` to cover more genre families, moods and languages: `metalhead`, `sad_songwriter`, `festival_edm`, `reggaeton_party`, `front_porch_country`, `soca_dancehall`, `smooth_rnb` and `hip_hop_gym`. The dataset has no soca genre, so `soca_dancehall` matches on dancehall and sets its numeric targets toward soca (more energy, higher valence, faster tempo). `smooth_rnb` targets the `soul` genre because Spotify's `r&b` label in this dataset mostly holds oldies and drill, while modern R&B (Frank Ocean, Alicia Keys, Ty Dolla $ign) is filed under soul. r&b songs still get related credit. `hip_hop_gym` is a workout profile for hip hop. Its targets come from the catalog's own hip hop songs: none are tagged aggressive and the most energetic is 0.85, so higher targets pulled in trip hop instead. A test checks that no two profiles share more than one top artist.

## Tools (Phase 3)

Three tools look up live information about a recommended artist. Each one is a single function that returns a dict and never raises. On success the dict has `"ok": True` plus the data; on failure it is `{"ok": False, "error": "..."}`. `src/lookup.py` runs all three in parallel:

```bash
python3 -m src.lookup "Kendrick Lamar" --city "Los Angeles"
```

| File | Function | What it does |
|---|---|---|
| `src/spotify.py` | `artist_with_top_tracks(name)` | Client-credentials auth (no user login). Finds the artist, preferring an exact name match, and returns their top tracks. |
| `src/concerts.py` | `get_events(artist, city=, state=, postal_code=)` | SeatGeek events. Resolves the artist to a SeatGeek **performer ID** (SeatGeek's version of Ticketmaster's attraction ID) and queries by that ID. Falls back to a text search, filtered to events naming the artist, only if no performer matches. |
| `src/setlists.py` | `setlist_with_links(artist)` | Most recent setlist.fm setlist with at least 5 songs. Each song is matched to a Spotify track, and covers are searched under the original artist. Falls back to Spotify playlists named after the artist if there's no setlist, setlist.fm fails, or fewer than 3 songs match. |

**Error handling** (`src/tool_utils.py`):
- Every request has a timeout of (5s connect, 15s read). `lookup.py` also gives the whole lookup a 60s deadline, so a hung tool is reported as timed out.
- Expected failures (missing key, 401/403, 429, timeouts, non-JSON) become a `ToolError` with a readable message. The `@tool_result` wrapper also catches anything unexpected.
- Error messages never include `requests` exception text, because it can contain the request URL, and SeatGeek's key is in the URL.
- No automatic waiting on 429s: spotipy's retries are turned off, so a rate limit returns at once instead of freezing the app. setlist.fm calls are spaced 1s apart and retried once on 429.

**API limits found while building this (2026-11-15):**
- Spotify (development-mode app): `GET /artists/{id}/top-tracks` returns 403, search accepts `limit` up to 10, and artist objects have no genres or popularity. `top_tracks` tries the endpoint once, then uses a track search for `artist:"<name>"` filtered to the artist's ID. Search ranks roughly by popularity, so the results match the real top tracks closely.
- SeatGeek: needs `SEATGEEK_CLIENT_ID` (the client ID, not the 64-character secret, which gives 403). Big touring acts often have 0 upcoming events listed. Events carry date, venue, city and a SeatGeek link; prices aren't used. Some past shows are still listed, and some listings carry placeholder dates years ahead (2031, 2032), so only the next 365 days are requested. Performer names are matched ignoring accents and "&" vs "and" (SeatGeek lists Tiësto as "Tiesto"). Across the 54 artists the 11 profiles recommend, 14 have shows in the next year. `SEATGEEK_MOCK=1` returns clearly labeled sample events without calling the API.

Tests: `tests/test_tools.py` (20 tests, no network) covers the fallbacks, status-code handling, key redaction, the 429 retry, and a lookup where one tool raises and one hangs.

## Orchestration (Phase 4)

```bash
python3 -m src.main festival_edm                          # artists, shows, setlists, ticket links, alerts
python3 -m src.main hip_hop_head "Los Angeles" --state CA # only shows near a city
python3 -m src.main festival_edm --agent                  # same job, Gemini chooses the tool calls
python3 -m src.alerts hip_hop_head --city "Los Angeles"   # only the new-show alerts
```

| File | What it does |
|---|---|
| `src/pipeline.py` | Fixed path: rank every artist for the profile, then walk down the ranking calling `get_events`. An artist with no shows (or a failed lookup) is skipped and the next one is tried, until 3 artists with shows are found or 10 have been checked. Spotify and setlist lookups then run in parallel for the kept artists. If nobody has shows, the top 3 are shown anyway with a note. |
| `src/agent.py` | Gemini (`GEMINI_MODEL` in `src/config.py`) with four tools: `recommend_artists_for_profile`, `find_concerts`, `get_setlist`, `get_top_tracks`. Each is a typed function with a Google-style docstring, turned into a declaration by `FunctionDeclaration.from_callable`. Automatic function calling is off; `run_agent()` runs the loop itself (max 15 model turns), so every step can be logged. |
| `logs/agent_traces.md` | One section per agent run: the prompt, the model's thought summaries and the text it writes before each tool call, every call with its arguments, status and time, a trimmed copy of each result, and the final answer. |
| `src/main.py` | CLI: profile plus an optional city (and `--state`). Prints alerts, then each artist with why it matches, Spotify link and top tracks, upcoming shows with their SeatGeek ticket/resale link, and the recent setlist with a Spotify link per song (or setlist playlists as a fallback), then the skipped artists. `--songs` and `--artists` keep the Phase 1 and 2 views. Profiles moved to `src/profiles.py`. |
| `src/alerts.py` | Remembers which events each profile has already been shown (`data/alerts_seen.json`, git-ignored) and reports only new ones. Alerts always cover the profile's top 5 artists. `main.py` reuses the events the pipeline already fetched and only calls SeatGeek for top-5 artists the pipeline didn't check (usually none, since it walks the ranking from #1). `python3 -m src.alerts` runs the same check on its own. `--reset` forgets a profile's history. |

**Pipeline vs agent** (`festival_edm`, no city, 2026-11-15): both returned Alesso, Tiësto and James Hype (ranks 1, 4 and 7) after skipping the same artists. The pipeline made 7 SeatGeek checks and took about 10s. The agent made 18 tool calls and took about 43s, because it checked artists in batches of five and so looked at ranks 8 to 10 even though 3 artists with shows had already been found.

**Notes:**
- "Resale link" is the SeatGeek event page, since SeatGeek is a resale marketplace. A festival or co-headline event can carry another act's name in its URL (Alesso's Dec 31 show is listed under Post Malone) because SeatGeek lists every performer on the bill.
- The first alert check for a profile reports every listed show as new. After that, only shows that appear later are reported. Alert keys are `artist::event id`.
- Tests: `tests/test_phase4.py` (12 tests, no network) covers the skip-to-next-artist fallback, the no-shows fallback, the alert store, and the agent loop with a scripted fake Gemini client. That includes the trace file, unknown tools, the step limit and API errors.

## Reliability and Guardrails (Phase 5)

```bash
python3 -m src.evaluate                                   # pass/fail summary against the live APIs
python3 -m src.evaluate --offline                         # same checks with fakes, no keys needed
python3 -m src.evaluate --profiles late_night_focus --out logs/x.md
```

| File | What it does |
|---|---|
| `src/guardrails.py` | **Input:** `validate_profile()` requires `genre` and `mood`, rejects unknown keys (with a "did you mean" hint for typos), rejects a genre or mood that no song in the catalog has, and checks every numeric target is a finite number in range (0–1 features, tempo 40–220, popularity a whole number 0–100, duration 30–1800 s). All problems are listed in one `ProfileError`. **Output:** `check_spotify()` passes an artist only if the Spotify lookup succeeded, matched the exact name (not Spotify's closest guess), and returned an `open.spotify.com/artist/...` link. |
| `src/pipeline.py` | Validates the profile before any API call. Shows an artist only if it passes `check_spotify`. Otherwise the artist goes to "Skipped" with the reason, and the walk continues down the ranking to fill the slot. The no-shows fallback also shows only verified artists. If Spotify is down, nothing is shown and the report says why. |
| `src/main.py`, `src/agent.py` | The CLI validates the profile before any mode runs and exits with code 2 and the message. The agent's `recommend_artists_for_profile` tool returns the validation error to the model. |
| `src/evaluate.py` | Runs 4 profiles (`hip_hop_head`, `pop_happy`, `metalhead`, `sad_songwriter`) through the pipeline and checks: profile valid, artists found, events returned, links valid, Spotify verified. Then runs 9 input cases and 3 output cases and prints input → behavior → result for each. Exit code 0 only if everything passes. |

**Results (2026-11-15):** saved in `logs/phase5_eval_live.md`, `logs/phase5_eval_live_late_night.md` and `logs/phase5_eval_offline.md`.
- Live: 31/32. Every profile found 3 Spotify-verified artists with well-formed links (57–88 links each). The one FAIL is `hip_hop_head` "events returned": none of its top 10 artists has SeatGeek shows in the next year, so it fell back to its top 3 without concerts.
- The output guardrail triggered on real data. Scanning the top 10 artists of all 11 profiles (107 artists) on Spotify, two did not resolve, both in `late_night_focus`: "Magn Us" resolved to *Magnus Ferrell* and "Von Von Bon" to *King Von*. Before Phase 5 these were shown with the wrong artist's link, labeled "closest Spotify match". Now ranks #1 and #3 are skipped and #2, #4 and #5 are shown.
- The evaluation also caught a gap in the first version of the validator: `popularity: 0.85` (a 0–1 value on a 0–100 scale) was inside the range and was accepted. Popularity now has to be a whole number, and the message suggests 85.
- Offline: 32/32.

**Limits:** "links valid" checks that each link is well formed for its service and came from that service's API. It does not open the link. The Spotify guardrail covers the pipeline only. The agent's final answer is free text written by Gemini, so it isn't filtered the same way.
- Tests: `tests/test_guardrails.py` (39 tests, no network) covers every rejection message, all 11 predefined profiles passing validation, drop-and-backfill, the no-shows fallback with an unverified artist, Spotify being down, the CLI exit code, and the offline evaluation passing.

## Phase 6: Web App (Streamlit)

```bash
streamlit run app.py
python3 -m src.main metalhead Denver --state CO --demo   # same sample data in the CLI
```

Pick a taste profile and an optional city and state, then press **Find concerts**. Each recommended artist gets a card showing why they match, their upcoming shows with SeatGeek ticket links, a Spotify button and top tracks, and their recent setlist. Artists that were passed over are listed in a collapsed "Why … were skipped" section. The **Top artists** and **Top songs** tabs work instantly, with no API calls.

- **Demo mode** uses the sample data in `src/fakes.py`, so the app runs without API keys. It turns on automatically when the keys aren't set in `.env`. Sample shows are labeled, and alerts aren't recorded.
- **Gemini toggle** runs the agent from Phase 4 instead of the fixed pipeline. It takes about 45 s.
- Live results are cached for 15 minutes, so changing tabs doesn't call the APIs again.
- The CLI and the app share one entry point, `pipeline.run_report()`, so they always show the same results. The song catalog is loaded once, by `recommender.load_catalog()`.
- Tests: `tests/test_app.py` drives the app headlessly in demo mode with Streamlit's `AppTest`.
