from pathlib import Path
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parent
movies = pd.read_csv(BASE_DIR / "movies.csv")

movies["genres"] = movies["genres"].fillna("").str.replace("|", " ", regex=False)

tfidf = TfidfVectorizer(stop_words="english")
tfidf_matrix = tfidf.fit_transform(movies["genres"])

indices = pd.Series(movies.index, index=movies["title"])
indices = indices[~indices.index.duplicated(keep="first")]


def recommend_movie(title, num_recommendations=5):
    if title not in indices:
        return ["Movie not found"]
    if num_recommendations <= 0:
        return []

    idx = int(indices[title])
    sim_scores = cosine_similarity(tfidf_matrix[idx], tfidf_matrix).flatten()
    sorted_indices = sim_scores.argsort()[::-1]

    recommendations = []
    seen_titles = {title}
    for i in sorted_indices:
        candidate_title = movies["title"].iloc[i]
        if candidate_title not in seen_titles:
            recommendations.append(candidate_title)
            seen_titles.add(candidate_title)
            if len(recommendations) == num_recommendations:
                break

    return recommendations
