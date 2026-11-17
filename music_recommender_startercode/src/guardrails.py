"""
Reliability guardrails (Phase 5).

Input guardrail: validate_profile() checks a taste profile before anything is
scored. It rejects, with one message listing every problem:
- a profile that isn't a dict, or is missing "genre" or "mood"
- a genre or mood that doesn't appear in the song catalog (it could never
  match, so every score would quietly drop), with a "did you mean" hint
- unknown keys, e.g. a typo like "enrgy" that the scorer would silently ignore
- numeric targets that aren't numbers, aren't finite, or are out of range
  (popularity must also be a whole number, which catches 0.85 for 85)

Numeric features are optional: the scorer reweights over whichever are present.

Output guardrail: check_spotify() decides whether a recommended artist
resolved on Spotify. The pipeline only shows artists that pass; the rest are
skipped with the reason and the next ranked artist is tried instead.
"""

import difflib
import math
import re
from typing import Dict, Iterable, List, Optional, Set

from src.recommender import WEIGHTS

REQUIRED_KEYS = ("genre", "mood")
CATEGORICAL_KEYS = ("genre", "mood")

# Allowed range for each numeric target. 0-1 features use Spotify's own scale;
# the others are wide enough for any real song but catch unit mistakes
# (tempo 0.8, duration in minutes, popularity 0-1 instead of 0-100).
NUMERIC_RANGES: Dict[str, tuple] = {
    "energy": (0.0, 1.0),
    "valence": (0.0, 1.0),
    "danceability": (0.0, 1.0),
    "acousticness": (0.0, 1.0),
    "speechiness": (0.0, 1.0),
    "instrumentalness": (0.0, 1.0),
    "tempo_bpm": (40.0, 220.0),
    "popularity": (0.0, 100.0),
    "duration_sec": (30.0, 1800.0),
}
# Spotify popularity is always an integer.
WHOLE_NUMBER_KEYS = {"popularity"}
KNOWN_KEYS = set(WEIGHTS)
assert KNOWN_KEYS == set(CATEGORICAL_KEYS) | set(NUMERIC_RANGES), "guardrail ranges out of sync with WEIGHTS"

SPOTIFY_ARTIST_URL = re.compile(r"^https://open\.spotify\.com/artist/[A-Za-z0-9]+$")


class ProfileError(ValueError):
    """A taste profile failed validation. str(e) lists every problem found."""

    def __init__(self, problems: List[str], name: Optional[str] = None):
        self.problems = problems
        label = f"profile '{name}'" if name else "profile"
        super().__init__(f"Invalid {label}:\n" + "\n".join(f"  - {p}" for p in problems))


def _hint(value: str, options: Iterable[str]) -> str:
    close = difflib.get_close_matches(value, sorted(options), n=3, cutoff=0.6)
    return f" Did you mean {' or '.join(repr(c) for c in close)}?" if close else ""


def catalog_vocab(songs: Iterable[Dict]) -> Dict[str, Set[str]]:
    """The genres and moods that appear in the catalog."""
    vocab: Dict[str, Set[str]] = {k: set() for k in CATEGORICAL_KEYS}
    for song in songs:
        for key in CATEGORICAL_KEYS:
            vocab[key].add(song[key])
    return vocab


def validate_profile(prefs, songs: Iterable[Dict], name: Optional[str] = None) -> Dict:
    """
    Returns the profile unchanged if it is valid; raises ProfileError otherwise.
    `songs` is the catalog, used to decide which genres and moods are known.
    """
    if not isinstance(prefs, dict):
        raise ProfileError([f"expected a dict of preferences, got {type(prefs).__name__}"], name)

    problems: List[str] = []
    vocab = catalog_vocab(songs)

    for key in REQUIRED_KEYS:
        if key not in prefs:
            problems.append(f"missing required key '{key}'")

    for key in prefs:
        if key not in KNOWN_KEYS:
            problems.append(f"unknown key {key!r}.{_hint(str(key), KNOWN_KEYS)}"
                            f" Allowed keys: {', '.join(sorted(KNOWN_KEYS))}")

    for key in CATEGORICAL_KEYS:
        if key not in prefs:
            continue
        value = prefs[key]
        if not isinstance(value, str) or not value.strip():
            problems.append(f"'{key}' must be a non-empty string, got {value!r}")
        elif value not in vocab[key]:
            listing = f" Known moods: {', '.join(sorted(vocab[key]))}." if key == "mood" else ""
            problems.append(f"unknown {key} {value!r}: no song in the catalog has it."
                            f"{_hint(value, vocab[key])}{listing}")

    for key, (low, high) in NUMERIC_RANGES.items():
        if key not in prefs:
            continue
        value = prefs[key]
        # bool is a subclass of int; True as an energy target is a mistake.
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            problems.append(f"'{key}' must be a number, got {type(value).__name__} {value!r}")
        elif not math.isfinite(value):
            problems.append(f"'{key}' must be a finite number, got {value!r}")
        elif not low <= value <= high:
            problems.append(f"'{key}' = {value} is out of range [{low:g}, {high:g}]")
        elif key in WHOLE_NUMBER_KEYS and value != int(value):
            # Catches a 0-1 value on a 0-100 scale, which the range alone can't.
            hint = f" Did you mean {round(value * 100)}?" if 0 < value < 1 else ""
            problems.append(f"'{key}' must be a whole number from {low:g} to {high:g}, got {value}.{hint}")

    if problems:
        raise ProfileError(problems, name)
    return prefs


def check_spotify(artist: str, result: Dict) -> Optional[str]:
    """
    Returns None if `result` (spotify.artist_with_top_tracks output) shows the
    artist resolved on Spotify, or the reason it didn't.

    Resolved means: the lookup succeeded, Spotify's match has the same name
    (not its "closest guess"), and the profile link is a real artist URL.
    A failed lookup also fails: the artist can't be confirmed, so it isn't shown.
    """
    if not result.get("ok"):
        return f"not verified on Spotify ({result.get('error', 'lookup failed')})"
    found = result.get("artist") or {}
    if not found.get("exact_match"):
        return f"not verified on Spotify (closest match was '{found.get('name', '?')}', not '{artist}')"
    if not SPOTIFY_ARTIST_URL.match(found.get("url") or ""):
        return f"not verified on Spotify (no valid artist link: {found.get('url')!r})"
    return None


# --- Location ----------------------------------------------------------------

_US_ZIP = re.compile(r"^\d{5}$")
_CA_POSTAL = re.compile(r"^[A-Z]\d[A-Z] ?\d[A-Z]\d$")
MAX_RANGE_MI = 200


def validate_postal_code(postal_code: str, range_mi: int = 50) -> str:
    """
    Checks a ZIP code search before calling SeatGeek: a 5-digit US ZIP or a
    Canadian postal code, and a radius from 1 to MAX_RANGE_MI miles. Returns
    the cleaned code; raises ValueError with a readable message otherwise.
    """
    code = (postal_code or "").strip().upper()
    if not (_US_ZIP.match(code) or _CA_POSTAL.match(code)):
        raise ValueError(f"'{postal_code}' isn't a ZIP code. Use 5 digits, e.g. 90012 "
                         "(or a Canadian postal code like M5V 3L9).")
    if not isinstance(range_mi, int) or isinstance(range_mi, bool) or not 1 <= range_mi <= MAX_RANGE_MI:
        raise ValueError(f"radius must be a whole number of miles from 1 to {MAX_RANGE_MI}, got {range_mi!r}")
    return code
