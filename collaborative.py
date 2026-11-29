from pathlib import Path
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parent
ratings = pd.read_csv(BASE_DIR / "ratings.csv")
movies = pd.read_csv(BASE_DIR / "movies.csv")

user_movie_matrix = ratings.pivot_table(
    index="userId",
    columns="movieId",
    values="rating"
).fillna(0)

user_similarity = cosine_similarity(user_movie_matrix)
movie_title_map = movies.drop_duplicates("movieId").set_index("movieId")["title"]


def recommend_for_user(user_id, num_recommendations=5):
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return ["User ID not found"]

    if user_id not in user_movie_matrix.index:
        return ["User ID not found"]
    if num_recommendations <= 0:
        return []

    user_idx = user_movie_matrix.index.get_loc(user_id)
    similarity_scores = user_similarity[user_idx].copy()
    similarity_scores[user_idx] = 0.0

    sim_sum = similarity_scores.sum()
    if sim_sum == 0:
        return []

    weighted_ratings = (similarity_scores @ user_movie_matrix.values) / sim_sum
    movie_scores = pd.Series(weighted_ratings, index=user_movie_matrix.columns)

    watched_movies = ratings.loc[ratings["userId"] == user_id, "movieId"]
    movie_scores = movie_scores.drop(watched_movies, errors="ignore")

    ranked_movie_ids = movie_scores.sort_values(ascending=False).index

    recommendations = []
    seen_titles = set()
    for mid in ranked_movie_ids:
        title = movie_title_map.get(mid)
        if title and title not in seen_titles:
            recommendations.append(title)
            seen_titles.add(title)
            if len(recommendations) == num_recommendations:
                break

    return recommendations
