"""
Streamlit front end for the music recommender.

    streamlit run app.py

Pick a taste profile and (optionally) a city. The Concerts tab runs the same
request as `python3 -m src.main` (src/pipeline.run_report): recommended
artists, their upcoming shows with ticket links, Spotify links and setlists.
Top songs and Top artists need no API calls.

Demo mode uses the sample data in src/fakes.py, so the app works without API
keys. It turns on by default when the keys aren't set.
"""

import base64
import re
from pathlib import Path

import pandas as pd
import streamlit as st

from src import config
from src.artists import recommend_artists
from src.guardrails import MAX_RANGE_MI, ProfileError, validate_postal_code, validate_profile
from src.pipeline import DEFAULT_WANT, run_report
from src.profiles import PROFILES, describe
from src.recommender import load_catalog, recommend_songs

MAX_REASONS = 4
MAX_SETLIST_SONGS = 10
STATE_RE = re.compile(r"^[A-Za-z]{2}$")

st.set_page_config(page_title="Concert Finder", page_icon="🎵", layout="wide")

BACKGROUND_IMAGE = Path(__file__).parent / "assets" / "background.jpg"


def set_background(image_path: Path) -> None:
    """Full-page background image with a dark panel behind the content for readability."""
    if not image_path.exists():
        return
    data = base64.b64encode(image_path.read_bytes()).decode()
    st.markdown(f"""
        <style>
        .stApp {{
            background-image: url("data:image/jpeg;base64,{data}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
        }}
        header[data-testid="stHeader"] {{ background: transparent; }}
        .block-container {{
            background-color: rgba(10, 10, 20, 0.72);
            border-radius: 14px;
            padding: 2rem 2.5rem;
            margin-top: 2rem;
        }}
        .stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3 {{
            color: #f2f2f7;
        }}
        </style>
    """, unsafe_allow_html=True)


set_background(BACKGROUND_IMAGE)


def keys_configured() -> bool:
    return all(v and v.strip() not in ("", "...") for v in
               (config.SPOTIFY_CLIENT_ID, config.SPOTIFY_CLIENT_SECRET, config.SEATGEEK_CLIENT_ID))


@st.cache_data(show_spinner=False)
def catalog():
    return load_catalog()


# Live results are cached for 15 minutes so reruns (every click) don't call the
# APIs again. Alerts are recorded once, on the first (uncached) run.
@st.cache_data(ttl=900, show_spinner=False)
def cached_report(profile, city, state, want, check_new_shows, demo, postal_code=None, range_mi=50):
    return run_report(profile, city, state, want=want, check_new_shows=check_new_shows, demo=demo,
                      postal_code=postal_code, range_mi=range_mi)


class AgentFailed(Exception):
    """Raised so a failed agent run isn't cached (Streamlit doesn't cache exceptions)."""


@st.cache_data(ttl=900, show_spinner=False)
def cached_agent(profile, city, state):
    from src.agent import run_agent
    run = run_agent(profile, city, state)
    if not run.final:
        raise AgentFailed(run.error or run.stop_reason)
    return run.final, run.tool_calls, run.fallback_reason


def when(event) -> str:
    if event.get("date_tbd") or not event.get("datetime_local"):
        return "Date TBA"
    return pd.Timestamp(event["datetime_local"]).strftime("%a %b %d, %Y · %I:%M %p")


def place(event) -> str:
    return ", ".join(p for p in (event.get("venue"), event.get("city"), event.get("state")) if p)


# --- sidebar -----------------------------------------------------------------

with st.sidebar:
    st.header("🎵 Your taste")
    profile = st.selectbox("Taste profile", list(PROFILES),
                           format_func=lambda p: f"{p.replace('_', ' ')}  ({describe(PROFILES[p])})")
    with st.expander("What's in this profile?"):
        st.json(PROFILES[profile])

    st.header("📍 Where")
    search_by = st.radio("Search by", ["ZIP code + radius", "City name"], horizontal=True,
                         help="ZIP code search includes nearby cities (Inglewood and Pasadena for "
                              "Los Angeles). City search only matches venues in that exact city.")
    city = state = zip_code = None
    radius = 50
    if search_by == "City name":
        city = st.text_input("City (optional)", placeholder="e.g. Los Angeles").strip() or None
        state = st.text_input("State (optional)", placeholder="e.g. CA", max_chars=2).strip().upper() or None
    else:
        zip_code = st.text_input("ZIP code (optional)", placeholder="e.g. 90012", max_chars=7).strip() or None
        radius = st.slider("Radius (miles)", 10, MAX_RANGE_MI, 50, step=10, disabled=not zip_code)

    st.header("⚙️ Options")
    want = st.slider("Artists with shows to find", 1, 5, DEFAULT_WANT)
    has_keys = keys_configured()
    demo = st.toggle("Demo mode (sample data)", value=not has_keys,
                     help="Uses made-up shows and links so the app runs without API keys.")
    if not has_keys and not demo:
        st.warning("API keys aren't set in .env, so live lookups will fail. Turn on demo mode.")
    use_agent = st.toggle("Let Gemini choose the tool calls", value=False, disabled=demo or bool(zip_code),
                          help="Slower (about 45 s). Not available in demo mode or with a ZIP code "
                               "search (the agent searches by city name).")
    alerts_on = st.toggle("Highlight new shows", value=True,
                          help="Flags shows you haven't seen before for this profile.")

songs = catalog()
prefs = PROFILES[profile]

st.title("Concert Finder")
st.caption(f"Recommendations from {len(songs):,} songs, matched to **{describe(prefs)}**.")

# Input guardrails run before anything else on the page.
problems = []
try:
    validate_profile(prefs, songs, name=profile)
except ProfileError as e:
    problems += e.problems
if state and not STATE_RE.match(state):
    problems.append(f"State must be a two-letter code like CA, got {state!r}.")
if zip_code:
    try:
        zip_code = validate_postal_code(zip_code, radius)
    except ValueError as e:
        problems.append(str(e))
if state and not city:
    st.sidebar.info("Searching the whole state. Add a city to narrow it down.")
if problems:
    st.error("**Can't run with these settings:**\n\n" + "\n".join(f"- {p}" for p in problems))
    st.stop()

tab_concerts, tab_artists, tab_songs = st.tabs(["🎟️ Concerts", "🎤 Top artists", "🎧 Top songs"])


# --- concerts ----------------------------------------------------------------

def show_alerts(report):
    a = report.alerts
    if a is None:  # "Highlight new shows" is off
        return
    if a.alerts:
        label = "on your first check, every listed show counts as new" if a.first_check else "since your last check"
        with st.expander(f"🔔 {len(a.alerts)} new show(s) {label}", expanded=not a.first_check):
            for al in a.alerts:
                e = al.event
                st.markdown(f"**{al.artist}**: {when(e)} · {place(e)} · [tickets]({e.get('url')})")
    else:
        st.caption("🔔 No new shows since your last check.")
    for artist, err in a.errors.items():
        st.caption(f"Couldn't check {artist} for new shows: {err}")


def show_artist(r, location: str):
    pick, sp = r.pick, r.spotify
    with st.container(border=True):
        head, score = st.columns([4, 1])
        head.subheader(f"#{r.rank} {pick.artist}")
        score.metric("Match", f"{pick.score:.0%}")
        score.progress(min(pick.score, 1.0))

        song, _, why = pick.songs[0]
        reasons = why.split("; ")[:MAX_REASONS]
        head.markdown(f"Best match: **{song['title']}** ({song['genre']} · {song['mood']})")
        head.caption(" · ".join(reasons))

        left, right = st.columns(2)
        with left:
            st.markdown("**🎟️ Upcoming shows**")
            c = r.concerts
            if not c.get("ok"):
                st.caption(f"Couldn't check shows: {c.get('error')}")
            elif not r.events:
                st.caption(f"No shows listed {location}.")
            else:
                if c.get("mock"):
                    st.caption("⚠️ Sample data, not real shows")
                df = pd.DataFrame([{"When": when(e), "Where": place(e), "Tickets": e.get("url")}
                                   for e in r.events])
                st.dataframe(df, hide_index=True, width="stretch",
                             column_config={"Tickets": st.column_config.LinkColumn(
                                 "Tickets / resale", display_text="SeatGeek ↗")})
        with right:
            st.markdown("**🎧 Listen**")
            if sp.get("ok"):
                st.link_button("Open on Spotify", sp["artist"]["url"])
                tracks = sp.get("top_tracks", [])[:3]
                if tracks:
                    st.markdown("\n".join(f"- [{t['name']}]({t['url']})" for t in tracks))
            show_setlist(r.setlist)


def show_setlist(sl):
    if not sl.get("ok"):
        st.caption(f"Setlist unavailable: {sl.get('error')}")
        return
    s = sl.get("setlist")
    if sl.get("source") == "setlist.fm" and s:
        with st.expander(f"Recent setlist: {s['date']}, {s['city']}"):
            st.markdown(f"[{s['venue']} on setlist.fm]({s['url']})")
            st.markdown("\n".join(f"{i}. [{t['song']}]({t['spotify']['url']})"
                                  for i, t in enumerate(sl["tracks"][:MAX_SETLIST_SONGS], 1)))
            if len(sl["tracks"]) > MAX_SETLIST_SONGS:
                st.caption(f"…and {len(sl['tracks']) - MAX_SETLIST_SONGS} more on setlist.fm")
    elif sl.get("playlists"):
        with st.expander("Live playlists"):
            st.caption("No recent setlist found, so here are playlists instead.")
            st.markdown("\n".join(f"- [{p['name']}]({p['url']})" for p in sl["playlists"]))


with tab_concerts:
    if zip_code:
        where = f"within {radius} mi of {zip_code}"
    elif city or state:
        where = "near " + ", ".join(p for p in (city, state) if p)
    else:
        where = ""
    run = st.button(f"Find concerts {where}".strip(), type="primary")
    use_agent = use_agent and not zip_code
    key = (profile, city, state, zip_code, radius, want, alerts_on, demo, use_agent)
    if run:
        st.session_state["last"] = key
    if st.session_state.get("last") != key:
        st.info("Choose your settings, then press **Find concerts**.")
    elif use_agent:
        with st.spinner("Gemini is choosing artists and checking shows… (about 45 s)"):
            try:
                final, calls, fallback = cached_agent(profile, city, state)
            except AgentFailed as e:
                final = None
                st.error(f"The agent didn't finish: {e}. Press **Find concerts** to try again, "
                         "or turn off the Gemini toggle to use the fixed pipeline.")
        if final:
            if fallback:
                st.info(f"Gemini fallback: {fallback}")
            st.markdown(final)
            st.caption(f"{calls} tool calls · trace saved to logs/agent_traces.md")
    else:
        msg = "Building sample results…" if demo else "Checking SeatGeek, Spotify and setlist.fm…"
        with st.spinner(msg):
            try:
                report = cached_report(profile, city, state, want, alerts_on, demo, zip_code, radius)
            except ProfileError as e:  # also checked above; kept as a backstop
                st.error(str(e))
                st.stop()
        result = report.result
        if report.demo:
            st.warning("**Demo mode:** shows, dates and links are sample data.")
        show_alerts(report)

        if not result.reports:
            st.error("None of the recommended artists could be confirmed on Spotify, so none are shown. "
                     "See below for why.")
        elif result.no_shows_found:
            st.info(f"None of your top artists have shows listed {result.location}. "
                    "Here are your best matches anyway.")
        for r in result.reports:
            show_artist(r, result.location)

        if result.skipped:
            with st.expander(f"Why {len(result.skipped)} higher-ranked artist(s) were skipped"):
                st.caption("Artists are checked in ranking order. An artist is skipped when they have no "
                           "upcoming shows, or when we couldn't confirm them on Spotify.")
                st.dataframe(pd.DataFrame([{"Rank": s.rank, "Artist": s.artist, "Reason": s.reason}
                                           for s in result.skipped]),
                             hide_index=True, width="stretch")


# --- top artists / songs (no API calls) --------------------------------------

with tab_artists:
    st.caption("Artists ranked by their best-matching song. No API calls.")
    for rank, pick in enumerate(recommend_artists(prefs, songs, k=5), start=1):
        with st.container(border=True):
            st.markdown(f"**#{rank} {pick.artist}** · match {pick.score:.0%} · "
                        f"{pick.song_count} song(s) in catalog")
            for song, score, why in pick.songs:
                st.markdown(f"- {song['title']} ({song['genre']} · {song['mood']}) **{score:.2f}**")
                st.caption(why)

with tab_songs:
    st.caption("The five songs closest to this profile. No API calls.")
    rows = [{"#": i, "Song": s["title"], "Artist": s["artist"], "Genre": s["genre"], "Mood": s["mood"],
             "Match": score, "Why": why}
            for i, (s, score, why) in enumerate(recommend_songs(prefs, songs, k=5), start=1)]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                 column_config={"Match": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f")})
