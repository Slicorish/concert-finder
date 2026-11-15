"""
Concert tool (Phase 3): upcoming SeatGeek events for an artist, by location.

SeatGeek's version of Ticketmaster's "attraction ID" is the performer ID. The
lookup first resolves the artist to a SeatGeek performer and asks for events
with `performers.id`, which only returns that artist's shows. Only if no
performer matches does it fall back to a free-text `q=` search, which is fuzzy,
so those results are filtered to events that list the artist as a performer. The response says
which path was used in "matched_by".

Location is optional: a city (and state), or a postal code with a radius.

Mock mode: set SEATGEEK_MOCK=1 in .env to get clearly labeled sample events
without calling SeatGeek, so later phases can be built while the key is broken.
It is opt-in so the app never shows made-up concerts by accident.
"""

import os
import unicodedata
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional

from src import config
from src.tool_utils import ToolError, get_json, require_key, tool_result

SERVICE = "SeatGeek"
BASE_URL = "https://api.seatgeek.com/2"


def _auth_params() -> Dict:
    params = {"client_id": require_key(SERVICE, config.SEATGEEK_CLIENT_ID, "SEATGEEK_CLIENT_ID")}
    if config.SEATGEEK_CLIENT_SECRET:
        params["client_secret"] = config.SEATGEEK_CLIENT_SECRET
    return params


def _ascii(text: str) -> str:
    """Drops accents: "Tiësto" -> "Tiesto", which is how SeatGeek spells it."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def _norm(text: str) -> str:
    """Case-, accent-, spacing- and "&"/"and"-insensitive form of a name."""
    return " ".join(_ascii(text).casefold().replace("&", " and ").split())


def find_performer(artist: str) -> Optional[Dict]:
    """Returns the SeatGeek performer whose name matches the artist, or None."""
    # SeatGeek's search is accent-sensitive, so also try the plain spelling.
    for query in dict.fromkeys([artist, _ascii(artist)]):
        match = _find_performer(query, artist)
        if match:
            return match
    return None


def _find_performer(query: str, artist: str) -> Optional[Dict]:
    data = get_json(SERVICE, f"{BASE_URL}/performers", params={**_auth_params(), "q": query, "per_page": 10})
    for p in data.get("performers", []):
        if _norm(p.get("name", "")) == _norm(artist):
            return {
                "id": p["id"],
                "name": p["name"],
                "slug": p.get("slug"),
                "url": p.get("url"),
                "upcoming_events": p.get("num_upcoming_events"),
            }
    return None


def _location_params(city, state, postal_code, range_mi) -> Dict:
    if postal_code:
        return {"postal_code": postal_code, "range": f"{range_mi}mi"}
    params = {}
    if city:
        params["venue.city"] = city
    if state:
        params["venue.state"] = state
    return params


def _utc(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


def _event_summary(e: Dict) -> Dict:
    venue = e.get("venue") or {}
    return {
        "id": e.get("id"),
        "title": e.get("title"),
        "datetime_local": e.get("datetime_local"),
        "date_tbd": e.get("datetime_tbd", False),
        "venue": venue.get("name"),
        "city": venue.get("city"),
        "state": venue.get("state"),
        "country": venue.get("country"),
        "url": e.get("url"),
        "performers": [p.get("name") for p in e.get("performers", [])],
    }


def _names_artist(event: Dict, artist: str) -> bool:
    # Performer list only: titles like "Candlelight: Coldplay & Imagine
    # Dragons" name the artist but are tribute shows.
    wanted = _norm(artist)
    return any(_norm(p or "") == wanted for p in event["performers"])


def _mock_events(artist: str, city: Optional[str]) -> List[Dict]:
    today = date.today()
    return [
        {
            "id": f"mock-{i}",
            "title": f"{artist} (sample event)",
            "datetime_local": f"{today + timedelta(days=days)}T20:00:00",
            "date_tbd": False,
            "venue": f"Sample Arena {i}",
            "city": city or "Sample City",
            "state": None,
            "country": "US",
            "url": None,
            "performers": [artist],
        }
        for i, days in enumerate([30, 58], start=1)
    ]


@tool_result
def get_events(
    artist: str,
    city: Optional[str] = None,
    state: Optional[str] = None,
    postal_code: Optional[str] = None,
    range_mi: int = 50,
    limit: int = 10,
    within_days: int = 365,
) -> Dict:
    """
    Upcoming concerts for an artist in the next `within_days` days, soonest
    first, optionally near a location. The window keeps out placeholder
    listings dated years ahead (some came back dated 2031 and 2032).

    Returns {"artist", "matched_by", "performer", "events", "mock"}. An empty
    "events" list is a valid answer (no shows found), not an error.
    """
    if os.getenv("SEATGEEK_MOCK") == "1":
        return {"artist": artist, "matched_by": "mock", "performer": None,
                "events": _mock_events(artist, city)[:limit], "mock": True}

    params = {
        **_auth_params(),
        **_location_params(city, state, postal_code, range_mi),
        "taxonomies.name": "concert",
        # SeatGeek still lists some past shows, so only ask for future ones.
        "datetime_utc.gte": _utc(datetime.now(timezone.utc)),
        "datetime_utc.lte": _utc(datetime.now(timezone.utc) + timedelta(days=within_days)),
        "sort": "datetime_local.asc",
        "per_page": max(1, min(limit, 50)),
    }
    performer = find_performer(artist)
    if performer:
        params["performers.id"] = performer["id"]
    else:
        params["q"] = artist

    data = get_json(SERVICE, f"{BASE_URL}/events", params=params)
    events = [_event_summary(e) for e in data.get("events", [])]
    if not performer:
        events = [e for e in events if _names_artist(e, artist)]

    return {
        "artist": artist,
        "matched_by": "performer_id" if performer else "text_search",
        "performer": performer,
        "events": events[:limit],
        "mock": False,
    }


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(get_events(" ".join(sys.argv[1:]) or "Kendrick Lamar"), indent=2))
