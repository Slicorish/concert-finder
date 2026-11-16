# Phase 5 evaluation (live APIs)

## Pipeline runs

| profile | profile valid | artists found | events returned | links valid | spotify verified |
|---|---|---|---|---|---|
| late_night_focus | PASS | PASS | FAIL | PASS | PASS |

### late_night_focus
- **PASS** profile valid: study / chill
- **PASS** artists found: 3/3: Sail & Weep, Dusty Decks, 4to28
- **FAIL** events returned: 0 event(s) across 0 artist(s)
- **PASS** links valid: 16/16 well formed
- **PASS** spotify verified: 3/3 shown artists resolve; 2 dropped by guardrail
- skipped: #1 Magn Us (no upcoming shows in the next year; not verified on Spotify (closest match was 'Magnus Ferrell', not 'Magn Us')); #3 Von Von Bon (no upcoming shows in the next year; not verified on Spotify (closest match was 'King Von', not 'Von Von Bon')); #6 Clint Is Quinn (no upcoming shows in the next year); #7 Nathan Kawanishi (no upcoming shows in the next year); #8 Silva Sax (no upcoming shows in the next year); #9 Moon Ladder (no upcoming shows in the next year); #10 Beat Oven (no upcoming shows in the next year)

## Guardrail examples (input -> behavior -> result)

| | guardrail | input | behavior | result |
|---|---|---|---|---|
| PASS | input | pop_happy (valid) | accepted | pipeline may run |
| PASS | input | unknown genre (typo): genre='hiphop' | rejected before any API call | unknown genre 'hiphop': no song in the catalog has it. Did you mean 'hip hop' or 'trip hop' or 'pop'? |
| PASS | input | unknown mood: mood='angry' | rejected before any API call | unknown mood 'angry': no song in the catalog has it. Known moods: aggressive, chill, confident, energetic, euphoric, happy, melancholic, relaxed, sad. |
| PASS | input | energy out of range: energy=1.5 | rejected before any API call | 'energy' = 1.5 is out of range [0, 1] |
| PASS | input | popularity on 0-1 scale: popularity=0.85 | rejected before any API call | 'popularity' must be a whole number from 0 to 100, got 0.85. Did you mean 85? |
| PASS | input | number given as string: tempo_bpm='fast' | rejected before any API call | 'tempo_bpm' must be a number, got str 'fast' |
| PASS | input | missing required key: no mood | rejected before any API call | missing required key 'mood' |
| PASS | input | unknown key (typo): enrgy=0.8 | rejected before any API call | unknown key 'enrgy'. Did you mean 'energy' or 'genre'? Allowed keys: acousticness, danceability, duration_sec, energy, genre, instrumentalness, mood, popularity, speechiness, tempo_bpm, valence |
| PASS | input | not a dict: ['pop', 'happy'] | rejected before any API call | expected a dict of preferences, got list |
| PASS | output | #1 artist 'Ed Sheeran': not found on Spotify | dropped #1 and backfilled with #4 (Rema) | shown: Harry Styles, Olivia Rodrigo, Rema; skipped: not verified on Spotify (No Spotify artist found for 'Ed Sheeran') |
| PASS | output | #1 artist 'Ed Sheeran': fuzzy match only | dropped #1 and backfilled with #4 (Rema) | shown: Harry Styles, Olivia Rodrigo, Rema; skipped: not verified on Spotify (closest match was 'Ed Sheeran Tribute Band', not 'Ed Sheeran') |
| PASS | output | #1 artist 'Ed Sheeran': Spotify unavailable | dropped #1 and backfilled with #4 (Rema) | shown: Harry Styles, Olivia Rodrigo, Rema; skipped: not verified on Spotify (Spotify rate limit reached (HTTP 429)) |

**Summary: 16/17 checks passed (1 profiles, 12 guardrail examples).**
