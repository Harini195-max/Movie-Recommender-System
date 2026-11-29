import html
import re
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from collaborative import recommend_for_user
from content_based import recommend_movie

TMDB_API_KEY = "9fe2357e8a8f0f3d64578c36493aa40a"
BASE_DIR = Path(__file__).resolve().parent
REQUEST_TIMEOUT = 8


def extract_year(title):
    match = re.search(r"\((\d{4})(?:[–-]\d{4})?\)\s*$", title.strip())
    return match.group(1) if match else None


def clean_title(title):
    cleaned = re.sub(r"\s*\(\d{4}(?:[–-]\d{4})?\)\s*$", "", title.strip()).strip()
    while re.search(r"\s+\([^()]+\)\s*$", cleaned):
        cleaned = re.sub(r"\s+\([^()]+\)\s*$", "", cleaned).strip()

    match = re.match(r"^(.*),\s*(The|An|A)$", cleaned)
    if match:
        cleaned = f"{match.group(2)} {match.group(1).strip()}"

    return cleaned


@st.cache_data(show_spinner=False)
def load_movie_data():
    movies_df = pd.read_csv(BASE_DIR / "movies.csv")
    links_df = pd.read_csv(BASE_DIR / "links.csv")
    merged = movies_df.merge(links_df[["movieId", "tmdbId"]], on="movieId", how="left")
    tmdb_map = {}
    for _, row in merged.drop_duplicates("title").iterrows():
        if pd.notna(row["tmdbId"]):
            tmdb_map[row["title"]] = int(row["tmdbId"])
    return movies_df, tmdb_map


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_movie_details(movie_title, tmdb_id=None):
    if tmdb_id is not None:
        try:
            response = requests.get(
                f"https://api.themoviedb.org/3/movie/{tmdb_id}",
                params={"api_key": TMDB_API_KEY},
                timeout=REQUEST_TIMEOUT,
            )
            if response.ok:
                movie = response.json()
                poster_path = movie.get("poster_path")
                return {
                    "poster": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else None,
                    "rating": movie.get("vote_average"),
                    "id": movie.get("id"),
                }
        except (requests.RequestException, ValueError):
            pass

    clean_movie = clean_title(movie_title)
    if not clean_movie:
        return None

    year = extract_year(movie_title)
    param_attempts = [{"api_key": TMDB_API_KEY, "query": clean_movie}]
    if year:
        param_attempts.insert(0, {"api_key": TMDB_API_KEY, "query": clean_movie, "year": year})

    for params in param_attempts:
        try:
            search_response = requests.get(
                "https://api.themoviedb.org/3/search/movie",
                params=params,
                timeout=REQUEST_TIMEOUT,
            )
            search_response.raise_for_status()
            search_data = search_response.json()
        except (requests.RequestException, ValueError):
            return None

        results = search_data.get("results")
        if results:
            movie = results[0]
            poster_path = movie.get("poster_path")
            return {
                "poster": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else None,
                "rating": movie.get("vote_average"),
                "id": movie.get("id"),
            }

    return None


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_trailer(movie_id):
    if not movie_id:
        return None

    try:
        video_response = requests.get(
            f"https://api.themoviedb.org/3/movie/{movie_id}/videos",
            params={"api_key": TMDB_API_KEY},
            timeout=REQUEST_TIMEOUT,
        )
        video_response.raise_for_status()
        video_data = video_response.json()
    except (requests.RequestException, ValueError):
        return None

    for video in video_data.get("results", []):
        if video.get("type") == "Trailer" and video.get("site") == "YouTube" and video.get("key"):
            return f"https://www.youtube.com/watch?v={video['key']}"

    return None


# PAGE CONFIG
st.set_page_config(
    page_title="Movie Recommender",
    page_icon="🎬",
    layout="wide",
)

# LOAD DATA
movies, title_to_tmdb_id = load_movie_data()

st.markdown("""
<style>
.stApp {
    background-color: #0b0f19;
    color: #f5f5f5;
    font-family: 'Segoe UI', sans-serif;
}

.hero-title {
    text-align: center;
    font-size: 3rem;
    font-weight: 800;
    color: #ffffff;
    margin-bottom: 8px;
}

.hero-sub {
    text-align: center;
    color: #9ca3af;
    margin-bottom: 30px;
}

.stButton>button {
    background-color: #e50914;
    color: white;
    border-radius: 10px;
    padding: 10px 20px;
    height: auto;
    width: auto;
    font-size: 16px;
    font-weight: 600;
    border: none;
    transition: all 0.25s ease;
}

.stButton>button:hover {
    background-color: #ff1e2d;
    transform: translateY(-2px);
    box-shadow: 0 8px 18px rgba(229,9,20,0.4);
}

section[data-testid="stSidebar"] {
    background-color: #111827;
}

.movie-card {
    background-color: #111827;
    border-radius: 16px;
    padding: 15px;
    margin-bottom: 20px;
    transition: all 0.3s ease;
    box-shadow: 0 4px 15px rgba(0,0,0,0.4);
}

.movie-card:hover {
    transform: translateY(-6px);
    box-shadow: 0 10px 25px rgba(229,9,20,0.3);
}

.movie-card img {
    border-radius: 12px;
    margin-bottom: 10px;
}

.rating {
    color: #facc15;
    font-weight: 600;
    margin-top: 5px;
}

.trailer-link {
    display: inline-block;
    margin-top: 8px;
    padding: 6px 14px;
    border-radius: 20px;
    background-color: #1f2937;
    color: #e50914;
    text-decoration: none;
    font-size: 14px;
    font-weight: 500;
}

.trailer-link:hover {
    background-color: #e50914;
    color: white;
}
</style>
""", unsafe_allow_html=True)

# HEADER
st.markdown("""
<div style='text-align:center; padding: 20px 0;'>
    <h1>🎬 AI Movie Recommender</h1>
    <p style='font-size:18px; opacity:0.8;'>
        Discover movies tailored just for you using Machine Learning
    </p>
</div>
""", unsafe_allow_html=True)

st.markdown("<hr style='opacity:0.2;'>", unsafe_allow_html=True)

st.sidebar.header("⚙️ Recommendation Settings")

option = st.sidebar.radio(
    "Choose Recommendation Type",
    ["Content-Based", "Collaborative Filtering"],
)

st.divider()


def render_recommendations(recs):
    if not recs:
        st.info("No recommendations found.")
        return

    if recs in (["Movie not found"], ["User ID not found"]):
        st.warning(recs[0])
        return

    for row_start in range(0, len(recs), 3):
        cols = st.columns(3)
        for col_idx, movie_title in enumerate(recs[row_start:row_start + 3]):
            details = fetch_movie_details(movie_title, title_to_tmdb_id.get(movie_title))
            safe_title = html.escape(movie_title)

            with cols[col_idx]:
                if details:
                    poster_html = (
                        f'<img src="{html.escape(details["poster"], quote=True)}" width="100%">'
                        if details.get("poster")
                        else ""
                    )
                    rating_val = details.get("rating")
                    rating_html = (
                        f'<div class="rating">⭐ {rating_val:.1f} / 10</div>'
                        if isinstance(rating_val, (int, float))
                        else ""
                    )
                    trailer_url = fetch_trailer(details.get("id"))
                    trailer_html = (
                        f'<a class="trailer-link" href="{html.escape(trailer_url, quote=True)}" target="_blank">▶ Watch Trailer</a>'
                        if trailer_url
                        else ""
                    )
                    st.markdown(
                        f"""
                        <div class="movie-card">
                            {poster_html}
                            <h4>{safe_title}</h4>
                            {rating_html}
                            {trailer_html}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f"""
                        <div class="movie-card">
                            <h4>{safe_title}</h4>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )


# CONTENT BASED
if option == "Content-Based":
    st.subheader("🎥 Select a Movie")

    movie = st.selectbox(
        "Choose a movie",
        movies["title"].drop_duplicates().sort_values().values,
    )

    if st.button("Get Recommendations 🚀", key="content_rec_btn"):
        with st.spinner("Finding similar movies..."):
            recs = recommend_movie(movie)

        if recs and recs != ["Movie not found"]:
            st.success("Here are movies you might enjoy:")
        render_recommendations(recs)

# COLLABORATIVE
else:
    st.subheader("👤 Enter User ID")

    user_id = st.number_input(
        "User ID (1–610)",
        min_value=1,
        max_value=610,
        step=1,
    )

    if st.button("Get Recommendations 🚀", key="collab_rec_btn"):
        with st.spinner("Analyzing user preferences..."):
            recs = recommend_for_user(user_id)

        if recs and recs != ["User ID not found"]:
            st.success("Recommended for this user:")
        render_recommendations(recs)

st.divider()
st.caption("Built using Streamlit • MovieLens Dataset • TMDB API • Cosine Similarity")
