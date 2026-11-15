# Agent traces

One section per `src/agent.py` run, newest last.

## Run 2026-11-15 18:41:19: `festival_edm`, anywhere

- Model: `gemini-3.5-flash`
- Model turns: 6, tool calls: 18
- Stopped: final answer

**Prompt:** My taste profile is "festival_edm". Find me concerts anywhere.

### Turn 1

**Reasoning (thought summary):**

> **My Approach to Finding the Perfect EDM Festival Artists**
>
> Okay, so the user's looking for some EDM festival recommendations, and they've given me a very specific "festival_edm" taste profile. They're open to anywhere, which simplifies things in a way, but also means I need to make sure I'm capturing a broad range of possibilities. My goal here is to give them a great list. So, before I actually start making any calls, I need to make sure I outline the actions I'm taking so that everything is done the right way.
>
> Therefore, the first step is to execute the tool `recommend_artists_for_profile` using "festival_edm" as the profile. I'm hoping this call will give me a solid base to work from. Let's see what we get!

**Reasoning:**

> I will start by recommending top artists for the "festival_edm" taste profile to find matching artists.

**Tool call:** `recommend_artists_for_profile(profile="festival_edm")` (ok, 0.0s)

```json
{"ok": true, "profile": "festival_edm", "taste": "edm / euphoric", "artists": [{"rank": 1, "artist": "Alesso", "score": 0.953, "top_songs": [{"title": "When I’m Gone (with Katy Perry)", "genre": "edm", "mood": "euphoric", "score": 0.953, "why": "genre match (edm) +0.20; mood match (euphoric) +0.20; energy close to target +0.15; valence close to target +0.08; acousticness close to target +0.07; danceability close to target +0.04; tempo_bpm close to target +0.04; speechiness close to target +0.08; popularity close to target +0.04; duration_sec close to target +0.03"}, {"title": "Words (feat. Zara Larsson)", "genre": "edm", "mood": "confident", "score": 0.693, "why": "genre match (edm) +0.20; acousticness close to target +0.07; danceability close to target +0.04; tempo_bpm close to target +0.04; speechiness close to target +0.08; popularity close to target +0.03"}]}, {"rank": 2, "artist": "Joel Corry", "score": 0.938, "top_songs": [{"title": "OUT OUT (feat. Charli XCX & Saweetie)", "genre": "edm", "mood": "euphoric", "score": 0.938, "why": "genre match (edm) +0.20; mood match (euphoric) +0.20; energy close to target +0.14; valence close to target +0.07; acousticness close to target +0... [2727 more chars]
```

### Turn 2

**Reasoning (thought summary):**

> **My Concert Search Strategy**
>
> Okay, so I've got my initial list of five artists: Alesso, Joel Corry, Riton, Tiësto, and MEDUZA. My goal now is to identify their upcoming concerts. To do this systematically and comprehensively, I'm going to iterate through the list, starting with the top-ranked artist, and call the `find_concerts` tool for each one. This ensures I get a complete picture of their touring schedules. I'll begin by focusing on Alesso.

**Reasoning:**

> I will now search for upcoming concerts for the top ranked artists in order (Alesso, Joel Corry, Riton, Tiësto, and MEDUZA) to see which ones have shows available.

**Tool call:** `find_concerts(artist="Alesso")` (ok, 0.2s)

```json
{"ok": true, "artist": "Alesso", "matched_by": "performer_id", "mock": false, "events": [{"title": "New Year's Eve Festival with Post Malone and Alesso", "datetime_local": "2026-12-31T22:00:00", "venue": "Delta Center", "city": "Salt Lake City", "state": "UT", "url": "https://seatgeek.com/post-malone-tickets/salt-lake-city-utah-delta-center-1-2026-12-31-10-pm/concert/18414663"}]}
```

**Tool call:** `find_concerts(artist="Joel Corry")` (ok, 0.2s)

```json
{"ok": true, "artist": "Joel Corry", "matched_by": "performer_id", "mock": false, "events": []}
```

**Tool call:** `find_concerts(artist="Riton")` (ok, 0.3s)

```json
{"ok": true, "artist": "Riton", "matched_by": "performer_id", "mock": false, "events": []}
```

**Tool call:** `find_concerts(artist="Tiësto")` (ok, 0.2s)

```json
{"ok": true, "artist": "Tiësto", "matched_by": "performer_id", "mock": false, "events": [{"title": "Tiesto", "datetime_local": "2026-11-21T22:30:00", "venue": "Omnia Las Vegas", "city": "Las Vegas", "state": "NV", "url": "https://seatgeek.com/tiesto-tickets/las-vegas-nevada-omnia-las-vegas-2026-11-21-10-30-pm/concert/18397749"}, {"title": "Coachella Music Festival - Weekend 1 Pass - with Dua Lipa, Tame Impala, SZA and more", "datetime_local": "2027-04-09T03:30:00", "venue": "Empire Polo Club", "city": "Indio", "state": "CA", "url": "https://seatgeek.com/coachella-tickets/indio-california-empire-polo-club-2027-04-09-3-30-am/music-festival/18192417"}, {"title": "Coachella Music Festival - Weekend 2 Pass - with Dua Lipa, Tame Impala, SZA and more", "datetime_local": "2027-04-16T03:30:00", "venue": "Empire Polo Club", "city": "Indio", "state": "CA", "url": "https://seatgeek.com/coachella-tickets/indio-california-empire-polo-club-2027-04-16-3-30-am/music-festival/18192419"}]}
```

**Tool call:** `find_concerts(artist="MEDUZA")` (ok, 0.3s)

```json
{"ok": true, "artist": "MEDUZA", "matched_by": "performer_id", "mock": false, "events": []}
```

### Turn 3

**Reasoning (thought summary):**

> **Analyzing Artist Data for Show Recommendations**
>
> Okay, here's the situation: I've got initial data on several artists and their scheduled shows. Looking at the data, Alesso has one show, and Tiësto has three. Joel Corry, Riton, and MEDUZA currently have no upcoming events listed. That's a total of 5 artists assessed so far.
>
> My objective is to identify at least three artists with scheduled shows, or, failing that, to review a maximum of ten artists total. Since I only have information on two artists with confirmed shows (Alesso, Tiësto), I need to check more. I've only checked five artists, and I'm not yet at my target.
>
> Therefore, the next logical step is to fetch the next five artists from the ranking. To do this, I'll call the `recommend_artists_for_profile` function. I'll use `start: 5` to begin where I left off, and `count: 5` to retrieve the next set of five artists. This should allow me to continue this process of building my list of artists.

**Reasoning:**

> Since Joel Corry, Riton, and MEDUZA have no upcoming shows, I will fetch the next 5 artists from the recommendation ranking to find a third artist with scheduled concerts.

**Tool call:** `recommend_artists_for_profile(start=5, count=5, profile="festival_edm")` (ok, 0.0s)

```json
{"ok": true, "profile": "festival_edm", "taste": "edm / euphoric", "artists": [{"rank": 6, "artist": "Regard", "score": 0.9, "top_songs": [{"title": "Ride It", "genre": "edm", "mood": "euphoric", "score": 0.9, "why": "genre match (edm) +0.20; mood match (euphoric) +0.20; energy close to target +0.13; acousticness close to target +0.06; danceability close to target +0.03; tempo_bpm close to target +0.04; speechiness close to target +0.08; popularity close to target +0.04; duration_sec close to target +0.02"}, {"title": "You", "genre": "house", "mood": "confident", "score": 0.611, "why": "genre related (house ~ edm) +0.10; valence close to target +0.07; acousticness close to target +0.07; danceability close to target +0.04; tempo_bpm close to target +0.03; speechiness close to target +0.08; popularity close to target +0.04; duration_sec close to target +0.03"}]}, {"rank": 7, "artist": "James Hype", "score": 0.879, "top_songs": [{"title": "Ferrari - Oliver Heldens Remix", "genre": "deep house", "mood": "euphoric", "score": 0.879, "why": "genre related (deep house ~ edm) +0.10; mood match (euphoric) +0.20; energy close to target +0.15; valence close to target +0.08; acousticness close ... [3011 more chars]
```

### Turn 4

**Reasoning (thought summary):**

> Okay, here's my take on those thoughts, tailored for an expert audience:
>
> **Analyzing Concert Data for Relevant Artists**
>
> Right, let's get down to brass tacks. I'm currently cross-referencing concert listings for a specific group of artists: Regard, James Hype, Marshall Jefferson, Majestic, and Inner City. The goal, as always, is to gain a deeper understanding of their current touring activity, geographical reach, and overall presence within the live music sphere. Essentially, I'm performing a targeted data scrape and analysis to identify relevant concerts and trends. Let me get right to it.

**Reasoning:**

> I will check upcoming concerts for Regard, James Hype, Marshall Jefferson, Majestic, and Inner City to find a third artist with shows.

**Tool call:** `find_concerts(artist="Regard")` (ok, 0.2s)

```json
{"ok": true, "artist": "Regard", "matched_by": "performer_id", "mock": false, "events": []}
```

**Tool call:** `find_concerts(artist="James Hype")` (ok, 0.4s)

```json
{"ok": true, "artist": "James Hype", "matched_by": "performer_id", "mock": false, "events": [{"title": "James Hype", "datetime_local": "2026-11-20T21:00:00", "venue": "The Midway - SF", "city": "San Francisco", "state": "CA", "url": "https://seatgeek.com/james-hype-tickets/san-francisco-california-the-midway-sf-2026-11-20-9-pm/concert/18674299"}, {"title": "James Hype (19+)", "datetime_local": "2026-12-11T22:00:00", "venue": "Harbour Event Centre", "city": "Vancouver", "state": "BC", "url": "https://seatgeek.com/james-hype-tickets/vancouver-canada-harbour-event-centre-2026-12-11-10-pm/concert/18750015"}]}
```

**Tool call:** `find_concerts(artist="Marshall Jefferson")` (ok, 0.3s)

```json
{"ok": true, "artist": "Marshall Jefferson", "matched_by": "performer_id", "mock": false, "events": []}
```

**Tool call:** `find_concerts(artist="Majestic")` (ok, 0.4s)

```json
{"ok": true, "artist": "Majestic", "matched_by": "performer_id", "mock": false, "events": []}
```

**Tool call:** `find_concerts(artist="Inner City")` (ok, 0.3s)

```json
{"ok": true, "artist": "Inner City", "matched_by": "text_search", "mock": false, "events": []}
```

### Turn 5

**Reasoning (thought summary):**

> Okay, here's my thought process laid out, assuming I'm an expert working through this:
>
> **Tackling the Artist Data Acquisition**
>
> Alright, perfect! We've got our list of artists with confirmed shows: Alesso, Tiësto, and James Hype. Now, let's refocus on the core of this task - step 3, which calls for: "For each artist with shows, call get_setlist and get_top_tracks."
>
> Before I get coding, I want to clearly state my intentions. Let's document our steps, ensuring clarity and transparency. So, I will proceed by looping through those three artists and, for each one, I will call the `get_setlist` and `get_top_tracks` functions to gather the necessary data. This will involve fetching their setlists and top tracks to build a comprehensive data profile. Okay, I'm ready. Let's start the processing.

**Reasoning:**

> I will now retrieve the recent setlists and top tracks (including Spotify links) for Alesso, Tiësto, and James Hype.

**Tool call:** `get_setlist(artist="Alesso")` (ok, 1.6s)

```json
{"ok": true, "source": "playlist_fallback", "setlist": null, "songs": [], "playlists": [{"name": "ALESSO SETLIST", "url": "https://open.spotify.com/playlist/1Z9eY1jjBWSRRHvN9KK14H"}, {"name": "Alesso EDC 2026", "url": "https://open.spotify.com/playlist/5PdvIw5tR3WsTr7QLGAlGt"}, {"name": "Alesso - Next Concert Setlist", "url": "https://open.spotify.com/playlist/2TTKI7r9imETN8xi21ZDZU"}], "notes": ["no recent setlist with at least 5 songs on setlist.fm"]}
```

**Tool call:** `get_top_tracks(artist="Alesso")` (ok, 0.8s)

```json
{"ok": true, "artist_url": "https://open.spotify.com/artist/4AVFqumd2ogHFlRbKIjp1t", "exact_match": true, "tracks": [{"name": "Heroes (we could be)", "url": "https://open.spotify.com/track/3zU9rdflI65tK4dkkNSp77"}, {"name": "I Like It (with Nate Smith)", "url": "https://open.spotify.com/track/3MBJxg2sT7CAdqYcdU8C5K"}, {"name": "Under Control (feat. Hurts)", "url": "https://open.spotify.com/track/4J7CKHCF3mdL4diUsmW8lq"}, {"name": "Let Me Go (with Alesso, Florida Georgia Line & watt)", "url": "https://open.spotify.com/track/5Gu0PDLN4YJeW75PpBSg9p"}, {"name": "If I Lose Myself - Alesso vs OneRepublic", "url": "https://open.spotify.com/track/1hZk9dktp4yRFTm0TrycuH"}]}
```

**Tool call:** `get_setlist(artist="Tiësto")` (ok, 3.3s)

```json
{"ok": true, "source": "setlist.fm", "setlist": {"date": "2026-09-27", "venue": "Warehouse Stage", "city": "San Francisco", "url": "https://www.setlist.fm/setlist/tiesto/2026/warehouse-stage-san-francisco-ca-1b758184.html"}, "songs": [{"song": "Adagio for Strings", "spotify_url": "https://open.spotify.com/track/7nHvS6UUhz2gJhj8TIROLX"}, {"song": "Silence", "spotify_url": "https://open.spotify.com/track/2OP7UAuQF1OJbjeYXa5fhm"}, {"song": "Echo Sax Finale", "spotify_url": "https://open.spotify.com/track/5r87pH2ofTqx375POjVKtc"}, {"song": "Stereo Love", "spotify_url": "https://open.spotify.com/track/11Iv8RCFmeImLOpaHYxKb4"}, {"song": "CANTSEETHESUN", "spotify_url": "https://open.spotify.com/track/5MKazjQCP8yKR23q59fRrS"}, {"song": "Just Be", "spotify_url": "https://open.spotify.com/track/2Qe2p6UaFg37XwYEn0PT5T"}, {"song": "Hard To Be Around", "spotify_url": "https://open.spotify.com/track/5rjtekAXWrmLGQKCYQ3ytF"}], "playlists": [], "notes": []}
```

**Tool call:** `get_top_tracks(artist="Tiësto")` (ok, 0.6s)

```json
{"ok": true, "artist_url": "https://open.spotify.com/artist/2o5jDhtHVPhrJdv3cEQ99Z", "exact_match": true, "tracks": [{"name": "CONTIGO (with Tiësto)", "url": "https://open.spotify.com/track/4UkUxO2WlKLc0Q1iEutGGh"}, {"name": "10:35", "url": "https://open.spotify.com/track/36gcliMRX1vCpgnrZE3dFZ"}, {"name": "Wasted", "url": "https://open.spotify.com/track/7m3povhdMDLZwuEKak0l0n"}, {"name": "Thank You (Not So Bad)", "url": "https://open.spotify.com/track/09CnYHiZ5jGT1wr1TXJ9Zt"}, {"name": "The Motto", "url": "https://open.spotify.com/track/3j11iDncb7ZeDMw7lFucqM"}]}
```

**Tool call:** `get_setlist(artist="James Hype")` (ok, 1.4s)

```json
{"ok": true, "source": "playlist_fallback", "setlist": null, "songs": [], "playlists": [{"name": "JAMES HYPE HITS🎧BEST OF REMIXES", "url": "https://open.spotify.com/playlist/3n451BkLGMulUV0DkXSfMU"}, {"name": "JAMES HYPE | Live Mixes 2026", "url": "https://open.spotify.com/playlist/5OmbbbdtxmCktCjdscUdeI"}, {"name": "James Hype - Tomorrowland 2023 mix", "url": "https://open.spotify.com/playlist/7vYBOYevObbLPMqqX8Wa98"}], "notes": ["no recent setlist with at least 5 songs on setlist.fm"]}
```

**Tool call:** `get_top_tracks(artist="James Hype")` (ok, 0.6s)

```json
{"ok": true, "artist_url": "https://open.spotify.com/artist/43BxCL6t4c73BQnIJtry5v", "exact_match": true, "tracks": [{"name": "Ferrari", "url": "https://open.spotify.com/track/4zN21mbAuaD0WqtmaTZZeP"}, {"name": "Seratonin", "url": "https://open.spotify.com/track/0SZKacJ8DMFQjmdUfSJX2C"}, {"name": "Waterfalls (feat. Sam Harper & Bobby Harvey)", "url": "https://open.spotify.com/track/1OcV53oesLQw3VTW9I3uD3"}, {"name": "Be Mine", "url": "https://open.spotify.com/track/3BENVzgDdwCiTGVtJbZGJd"}, {"name": "Don't Wake Me Up", "url": "https://open.spotify.com/track/3sU1L9okYWbN61oHZNQTfh"}]}
```

### Turn 6

**Reasoning (thought summary):**

> **Here's the breakdown of my analysis:**
>
> Okay, let's make sure everything is perfect. I've gone through each artist, and here's what I've found.
>
> 1.  **Alesso:** The reasoning here is solid; he fits the `festival_edm` profile because of his euphoric EDM tracks. The provided SeatGeek link (https://seatgeek.com/post-malone-tickets/salt-lake-city-utah-delta-center-1-2026-12-31-10-pm/concert/18414663) appears valid, even if the venue/date are unexpected. No setlist on setlist.fm, so I've linked the Spotify playlists instead: \[ALESSO SETLIST](https://open.spotify.com/playlist/1Z9eY1jjBWSRRHvN9KK14H), \[Alesso EDC 2026](https://open.spotify.com/playlist/5PdvIw5tR3WsTr7QLGAlGt), and \[Alesso - Next Concert Setlist](https://open.spotify.com/playlist/2TTKI7r9imETN8xi21ZDZU). His Spotify link is: https://open.spotify.com/artist/4AVFqumd2ogHFlRbKIjp1t
>
> 2.  **Tiësto:** Just as I expected, he's a perfect match for the profile, with his high-energy, euphoric EDM style. The SeatGeek links for his shows all look legitimate (https://seatgeek.com/tiesto-tickets/las-vegas-nevada-omnia-las-vegas-2026-11-21-10-30-pm/concert/18397749), (https://seatgeek.com/coachella-tickets/indio-california-empire-polo-club-2027-04-09-3-30-am/music-festival/18192417) and (https://seatgeek.com/coachella-tickets/indio-california-empire-polo-club-2027-04-16-3-30-am/music-festival/18192419). The setlist from setlist.fm (https://www.setlist.fm/setlist/tiesto/2026/warehouse-stage-san-francisco-ca-1b758184.html) with song links: \[Adagio for Strings](https://open.spotify.com/track/7nHvS6UUhz2gJhj8TIROLX), \[Silence](https://open.spotify.com/track/2OP7UAuQF1OJbjeYXa5fhm), \[Echo Sax Finale](https://open.spotify.com/track/5r87pH2ofTqx375POjVKtc), \[Stereo Love](https://open.spotify.com/track/11Iv8RCFmeImLOpaHYxKb4), \[CANTSEETHESUN](https://open.spotify.com/track/5MKazjQCP8yKR23q59fRrS). His Spotify link is: https://open.spotify.com/artist/2o5jDhtHVPhrJdv3cEQ99Z
>
> 3.  **James Hype:** The profile match is on point; his tracks align with that festival EDM vibe. Valid SeatGeek links for his shows: (https://seatgeek.com/james-hype-tickets/san-francisco-california-the-midway-sf-2026-11-20-9-pm/concert/18674299) and (https://seatgeek.com/james-hype-tickets/vancouver-canada-harbour-event-centre-2026-12-11-10-pm/concert/18750015). No setlist on setlist.fm again, so Spotify playlists will have to do: \[JAMES HYPE HITS🎧BEST OF REMIXES](https://open.spotify.com/playlist/3n451BkLGMulUV0DkXSfMU), \[JAMES HYPE | Live Mixes 2026](https://open.spotify.com/playlist/5OmbbbdtxmCktCjdscUdeI), and \[James Hype - Tomorrowland 2023 mix](https://open.spotify.com

### Final answer

Here are the concert recommendations for your **festival_edm** taste profile:

---

### 1. Alesso
* **Why they match:** Fits the euphoric festival EDM profile with tracks like *"When I’m Gone (with Katy Perry)"* (EDM, euphoric mood) and *"Words (feat. Zara Larsson)"* (EDM, confident mood).
* **Upcoming Shows:**
  * **Dec 31, 2026** at Delta Center in Salt Lake City, UT — [Ticket & Resale Info](https://seatgeek.com/post-malone-tickets/salt-lake-city-utah-delta-center-1-2026-12-31-10-pm/concert/18414663)
* **Recent Setlist / Playlists:** No recent setlist was available on setlist.fm. Spotify setlist playlists:
  * [ALESSO SETLIST](https://open.spotify.com/playlist/1Z9eY1jjBWSRRHvN9KK14H)
  * [Alesso EDC 2026](https://open.spotify.com/playlist/5PdvIw5tR3WsTr7QLGAlGt)
  * [Alesso - Next Concert Setlist](https://open.spotify.com/playlist/2TTKI7r9imETN8xi21ZDZU)
* **Spotify Artist Page:** [Alesso on Spotify](https://open.spotify.com/artist/4AVFqumd2ogHFlRbKIjp1t)

---

### 2. Tiësto
* **Why they match:** A festival EDM staple featuring euphoric and energetic tracks like *"Hot In It"* (EDM, euphoric mood) and *"Don't Be Shy"* (EDM, energetic mood).
* **Upcoming Shows:**
  * **Nov 21, 2026** at Omnia Las Vegas in Las Vegas, NV — [Ticket & Resale Info](https://seatgeek.com/tiesto-tickets/las-vegas-nevada-omnia-las-vegas-2026-11-21-10-30-pm/concert/18397749)
  * **Apr 9, 2027** at Empire Polo Club in Indio, CA (Coachella Weekend 1) — [Ticket & Resale Info](https://seatgeek.com/coachella-tickets/indio-california-empire-polo-club-2027-04-09-3-30-am/music-festival/18192417)
  * **Apr 16, 2027** at Empire Polo Club in Indio, CA (Coachella Weekend 2) — [Ticket & Resale Info](https://seatgeek.com/coachella-tickets/indio-california-empire-polo-club-2027-04-16-3-30-am/music-festival/18192419)
* **Recent Setlist:** [September 27, 2026 at Warehouse Stage in San Francisco, CA](https://www.setlist.fm/setlist/tiesto/2026/warehouse-stage-san-francisco-ca-1b758184.html)
  * Song links:
    * [*Adagio for Strings*](https://open.spotify.com/track/7nHvS6UUhz2gJhj8TIROLX)
    * [*Silence*](https://open.spotify.com/track/2OP7UAuQF1OJbjeYXa5fhm)
    * [*Echo Sax Finale*](https://open.spotify.com/track/5r87pH2ofTqx375POjVKtc)
    * [*Stereo Love*](https://open.spotify.com/track/11Iv8RCFmeImLOpaHYxKb4)
    * [*CANTSEETHESUN*](https://open.spotify.com/track/5MKazjQCP8yKR23q59fRrS)
* **Spotify Artist Page:** [Tiësto on Spotify](https://open.spotify.com/artist/2o5jDhtHVPhrJdv3cEQ99Z)

---

### 3. James Hype
* **Why they match:** Matches festival EDM energy with euphoric and upbeat tracks like *"Ferrari - Oliver Heldens Remix"* (deep house, euphoric mood) and *"Ferrari"* (dance, happy mood).
* **Upcoming Shows:**
  * **Nov 20, 2026** at The Midway - SF in San Francisco, CA — [Ticket & Resale Info](https://seatgeek.com/james-hype-tickets/san-francisco-california-the-midway-sf-2026-11-20-9-pm/concert/18674299)
  * **Dec 11, 2026** at Harbour Event Centre in Vancouver, BC — [Ticket & Resale Info](https://seatgeek.com/james-hype-tickets/vancouver-canada-harbour-event-centre-2026-12-11-10-pm/concert/18750015)
* **Recent Setlist / Playlists:** No recent setlist was available on setlist.fm. Spotify setlist playlists:
  * [JAMES HYPE HITS🎧BEST OF REMIXES](https://open.spotify.com/playlist/3n451BkLGMulUV0DkXSfMU)
  * [JAMES HYPE | Live Mixes 2026](https://open.spotify.com/playlist/5OmbbbdtxmCktCjdscUdeI)
  * [James Hype - Tomorrowland 2023 mix](https://open.spotify.com/playlist/7vYBOYevObbLPMqqX8Wa98)
* **Spotify Artist Page:** [James Hype on Spotify](https://open.spotify.com/artist/43BxCL6t4c73BQnIJtry5v)

---

### Artists Skipped
The following artists were skipped because no upcoming concert dates were found on SeatGeek:
* **Joel Corry** (Rank 2)
* **Riton** (Rank 3)
* **MEDUZA** (Rank 5)
* **Regard** (Rank 6)
* **Marshall Jefferson** (Rank 8)
* **Majestic** (Rank 9)
* **Inner City** (Rank 10)

---
