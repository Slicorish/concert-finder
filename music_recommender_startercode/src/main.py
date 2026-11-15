"""
Command line runner for the Music Recommender Simulation.

This file helps you quickly run and test your recommender.

You will implement the functions in recommender.py:
- load_songs
- score_song
- recommend_songs
"""

import sys

from src.artists import recommend_artists
from src.recommender import load_songs, recommend_songs

# Taste profile: someone studying or coding late at night. Keys match the
# column names in data/songs.csv so score_song can compare them directly.
LATE_NIGHT_FOCUS = {
    # Categorical: exact-match preferences
    "genre": "study",   # closest Spotify genre to lofi; the dataset has no "lofi"
    "mood": "chill",    # low energy, mid valence (see derive_mood)
    # Numeric 0-1 targets: the ideal value for each feature
    "energy": 0.40,            # calm, not sleepy
    "valence": 0.58,           # emotionally neutral
    "danceability": 0.60,      # steady beat, not made for dancing
    "acousticness": 0.75,      # warm, organic textures
    "speechiness": 0.04,       # lyrics would be distracting
    "instrumentalness": 0.85,  # mostly or entirely instrumental
    # Numeric, other scales: normalize before comparing
    "tempo_bpm": 80,           # slow, unhurried pulse
    "popularity": 55,          # 0-100; neither chart-topping nor obscure
    "duration_sec": 190,       # short loops that are easy to leave on repeat
}

# Contrast profile: high-energy, vocal-heavy, fully produced. It sits opposite
# LATE_NIGHT_FOCUS on energy, acousticness, speechiness and instrumentalness.
HIP_HOP_HEAD = {
    "genre": "hip hop",
    "mood": "confident",
    "energy": 0.80,
    "valence": 0.58,
    "danceability": 0.85,
    "acousticness": 0.08,
    "speechiness": 0.30,
    "instrumentalness": 0.0,
    "tempo_bpm": 92,
    "popularity": 80,
    "duration_sec": 215,
}


# Upbeat mainstream profile: bright, danceable, popular, vocal-forward.
POP_HAPPY = {
    "genre": "pop",
    "mood": "happy",
    "energy": 0.80,
    "valence": 0.85,
    "danceability": 0.80,
    "acousticness": 0.20,
    "speechiness": 0.08,
    "instrumentalness": 0.0,
    "tempo_bpm": 118,
    "popularity": 85,
    "duration_sec": 200,
}

# Phase 2 profiles: added for diversity across genre families, moods and
# languages, so artist ranking is tested beyond pop / hip hop / study.

# Loud, dark and fast: low valence, high energy, almost no acoustic sound.
METALHEAD = {
    "genre": "metal",
    "mood": "aggressive",
    "energy": 0.92,
    "valence": 0.25,
    "danceability": 0.40,
    "acousticness": 0.02,
    "speechiness": 0.08,
    "instrumentalness": 0.10,
    "tempo_bpm": 140,
    "popularity": 60,
    "duration_sec": 260,
}

# Sad acoustic songwriter: quiet, vocal-led, slow, low valence.
SAD_SONGWRITER = {
    "genre": "singer songwriter",
    "mood": "sad",
    "energy": 0.30,
    "valence": 0.25,
    "danceability": 0.45,
    "acousticness": 0.80,
    "speechiness": 0.04,
    "instrumentalness": 0.02,
    "tempo_bpm": 100,
    "popularity": 65,
    "duration_sec": 230,
}

# Club / festival electronic: euphoric, danceable, mostly instrumental.
FESTIVAL_EDM = {
    "genre": "edm",
    "mood": "euphoric",
    "energy": 0.90,
    "valence": 0.65,
    "danceability": 0.75,
    "acousticness": 0.03,
    "speechiness": 0.06,
    "instrumentalness": 0.40,
    "tempo_bpm": 126,
    "popularity": 70,
    "duration_sec": 210,
}

# Non-English, rhythm-first: reggaeton is upbeat, very danceable, mid tempo.
REGGAETON_PARTY = {
    "genre": "reggaeton",
    "mood": "happy",
    "energy": 0.72,
    "valence": 0.70,
    "danceability": 0.85,
    "acousticness": 0.15,
    "speechiness": 0.10,
    "instrumentalness": 0.0,
    "tempo_bpm": 95,
    "popularity": 80,
    "duration_sec": 200,
}

# Laid-back older styles: relaxed country with acoustic instruments.
FRONT_PORCH_COUNTRY = {
    "genre": "country",
    "mood": "relaxed",
    "energy": 0.45,
    "valence": 0.70,
    "danceability": 0.60,
    "acousticness": 0.60,
    "speechiness": 0.04,
    "instrumentalness": 0.0,
    "tempo_bpm": 110,
    "popularity": 60,
    "duration_sec": 210,
}

# Caribbean carnival: dancehall's groove with soca's high-energy, feel-good
# drive. The dataset has no "soca" genre, so genre matches on dancehall
# (reggae, dub and ska earn related credit) and the numeric targets lean soca:
# more energy, higher valence and a faster tempo than typical dancehall.
SOCA_DANCEHALL = {
    "genre": "dancehall",
    "mood": "euphoric",
    "energy": 0.80,
    "valence": 0.75,
    "danceability": 0.80,
    "acousticness": 0.10,
    "speechiness": 0.10,
    "instrumentalness": 0.0,
    "tempo_bpm": 115,
    "popularity": 65,
    "duration_sec": 200,
}

# Smooth late-night R&B: mid-low energy, moody, vocal-led but not rap.
# Genre is "soul", not "r&b": in this dataset Spotify's r-n-b label mostly
# holds oldies (Roy Orbison, Chuck Berry) and drill, while modern R&B (Frank
# Ocean, Alicia Keys, Ty Dolla $ign) sits under soul. r&b songs still earn
# related credit because both are in the same RELATED_GENRES group.
SMOOTH_RNB = {
    "genre": "soul",
    "mood": "chill",
    "energy": 0.45,
    "valence": 0.45,
    "danceability": 0.70,
    "acousticness": 0.25,
    "speechiness": 0.06,
    "instrumentalness": 0.0,
    "tempo_bpm": 100,
    "popularity": 70,
    "duration_sec": 210,
}

# Hip hop for lifting: the hype end of hip hop, faster and more energetic
# than HIP_HOP_HEAD. Targets are set from the catalog's own hip hop songs:
# none are tagged "aggressive" and the most energetic sits at 0.85, so asking
# for more pulled in trip hop instead. "energetic" is the hardest-hitting
# hip hop mood the data has.
HIP_HOP_GYM = {
    "genre": "hip hop",
    "mood": "energetic",
    "energy": 0.80,
    "valence": 0.50,
    "danceability": 0.75,
    "acousticness": 0.05,
    "speechiness": 0.15,
    "instrumentalness": 0.0,
    "tempo_bpm": 130,
    "popularity": 80,
    "duration_sec": 200,
}

# Pick one from the command line: python3 -m src.main pop_happy
PROFILES = {
    "late_night_focus": LATE_NIGHT_FOCUS,
    "hip_hop_head": HIP_HOP_HEAD,
    "pop_happy": POP_HAPPY,
    "metalhead": METALHEAD,
    "sad_songwriter": SAD_SONGWRITER,
    "festival_edm": FESTIVAL_EDM,
    "reggaeton_party": REGGAETON_PARTY,
    "front_porch_country": FRONT_PORCH_COUNTRY,
    "soca_dancehall": SOCA_DANCEHALL,
    "smooth_rnb": SMOOTH_RNB,
    "hip_hop_gym": HIP_HOP_GYM,
}

WIDTH = 60
BAR_LEN = 20


def format_recommendation(rank: int, song: dict, score: float, explanation: str) -> str:
    """Renders one recommendation as a small card: title, score bar, reasons."""
    filled = round(score * BAR_LEN)
    bar = "█" * filled + "░" * (BAR_LEN - filled)
    lines = [
        "─" * WIDTH,
        f"#{rank}  {song['title']}",
        f"    {song['artist']} · {song['genre']} · {song['mood']}",
        f"    Score: {score:.2f} / 1.00  {bar}",
        "    Why:",
    ]
    lines += [f"      • {reason}" for reason in explanation.split("; ")]
    return "\n".join(lines)


def print_artists(user_prefs: dict, songs: list) -> None:
    """Prints the top 5 artists for a profile with their best matching songs."""
    picks = recommend_artists(user_prefs, songs, k=5)
    print("=" * WIDTH)
    print(f"TOP {len(picks)} ARTISTS  ({len(songs)} songs scanned, ranked by best song)")
    print(f"Profile: {user_prefs.get('genre', 'any genre')} / {user_prefs.get('mood', 'any mood')}")
    print("=" * WIDTH)
    for rank, pick in enumerate(picks, start=1):
        print("─" * WIDTH)
        print(f"#{rank}  {pick.artist}  ({pick.score:.2f}, {pick.song_count} song(s) in catalog)")
        for song, score, explanation in pick.songs:
            print(f"    • {song['title']} · {song['genre']} · {song['mood']} · {score:.2f}")
            print(f"        {explanation}")
    print("─" * WIDTH)


def main() -> None:
    """Loads the songs and prints the top 5 songs (or artists, with --artists) for a profile."""
    songs = load_songs("data/songs.csv")

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    name = args[0] if args else "late_night_focus"
    if name not in PROFILES:
        sys.exit(f"Unknown profile '{name}'. Choose from: {', '.join(PROFILES)}")
    user_prefs = PROFILES[name]

    if "--artists" in sys.argv:
        print_artists(user_prefs, songs)
        return

    recommendations = recommend_songs(user_prefs, songs, k=5)

    print("=" * WIDTH)
    print(f"TOP {len(recommendations)} RECOMMENDATIONS  ({len(songs)} songs scanned)")
    print(f"Profile: {user_prefs.get('genre', 'any genre')} / {user_prefs.get('mood', 'any mood')}")
    print("=" * WIDTH)
    for rank, (song, score, explanation) in enumerate(recommendations, start=1):
        print(format_recommendation(rank, song, score, explanation))
    print("─" * WIDTH)


if __name__ == "__main__":
    main()
