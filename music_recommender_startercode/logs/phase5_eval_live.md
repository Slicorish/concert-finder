# Phase 5 evaluation (live APIs)

## Pipeline runs

| profile | profile valid | artists found | events returned | links valid | spotify verified |
|---|---|---|---|---|---|
| hip_hop_head | PASS | PASS | FAIL | PASS | PASS |
| pop_happy | PASS | PASS | PASS | PASS | PASS |
| metalhead | PASS | PASS | PASS | PASS | PASS |
| sad_songwriter | PASS | PASS | PASS | PASS | PASS |

### hip_hop_head
- **PASS** profile valid: hip hop / confident
- **PASS** artists found: 3/3: AP Dhillon, Kendrick Lamar, Travis Scott
- **FAIL** events returned: 0 event(s) across 0 artist(s)
- **PASS** links valid: 57/57 well formed
- **PASS** spotify verified: 3/3 shown artists resolve
- skipped: #4 Drake (no upcoming shows in the next year); #5 J. Cole (no upcoming shows in the next year); #6 Estelle (no upcoming shows in the next year); #7 Rag'n'Bone Man (no upcoming shows in the next year); #8 Lil Tjay (no upcoming shows in the next year); #9 Frank Ocean (no upcoming shows in the next year); #10 Wet Wet Wet (no upcoming shows in the next year)

### pop_happy
- **PASS** profile valid: pop / happy
- **PASS** artists found: 3/3: Harry Styles, Olivia Rodrigo, Montell Jordan
- **PASS** events returned: 21 event(s) across 3 artist(s)
- **PASS** links valid: 74/74 well formed
- **PASS** spotify verified: 3/3 shown artists resolve
- skipped: #1 Ed Sheeran (no upcoming shows in the next year); #4 Rema (no upcoming shows in the next year); #5 The Human League (no upcoming shows in the next year); #6 Fine Young Cannibals (no upcoming shows in the next year); #7 Koffee (no upcoming shows in the next year); #8 Jatin-Lalit (no upcoming shows in the next year); #9 Michael Bublé (no upcoming shows in the next year)

### metalhead
- **PASS** profile valid: metal / aggressive
- **PASS** artists found: 3/3: Alice Cooper, Slipknot, The Plot In You
- **PASS** events returned: 25 event(s) across 3 artist(s)
- **PASS** links valid: 88/88 well formed
- **PASS** spotify verified: 3/3 shown artists resolve

### sad_songwriter
- **PASS** profile valid: singer songwriter / sad
- **PASS** artists found: 3/3: John Mayer, Lauren Spencer Smith, Bryan Adams
- **PASS** events returned: 21 event(s) across 3 artist(s)
- **PASS** links valid: 85/85 well formed
- **PASS** spotify verified: 3/3 shown artists resolve
- skipped: #1 Clinton Kane (no upcoming shows in the next year); #2 GANGGA (no upcoming shows in the next year); #3 Stephen Sanchez (no upcoming shows in the next year); #4 Sarah Cothran (no upcoming shows in the next year); #7 Sufjan Stevens (no upcoming shows in the next year)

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

**Summary: 31/32 checks passed (4 profiles, 12 guardrail examples).**
