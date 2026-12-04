"""Score how well a catalogue topic answers a free-text study query."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

MODEL_PATH = Path(__file__).with_name("topic_models.joblib")
REPORT_PATH = Path(__file__).with_name("topic_model.json")
FEATURES = ("name_words", "notes_words", "name_characters", "notes_term_coverage")
QUERY_LIMIT = 120
DEFAULT_TOPIC_MODEL = "logistic_regression"
TOPIC_MODELS = {
    DEFAULT_TOPIC_MODEL: "Logistic Regression",
    "decision_tree": "Decision Tree",
    "random_forest": "Random Forest",
}


def topic_text(topic: dict) -> tuple[str, str]:
    names = " ".join([topic["name"], *topic["aliases"]])
    notes = " ".join([topic["summary"], *topic["key_points"]])
    return names, notes


@lru_cache(maxsize=16)
def _topic_index(documents: tuple[tuple[str, str], ...]) -> tuple:
    names, notes = zip(*documents)
    channels = (
        (names, TfidfVectorizer(strip_accents="unicode", ngram_range=(1, 2))),
        (notes, TfidfVectorizer(strip_accents="unicode", stop_words="english")),
        (names, TfidfVectorizer(strip_accents="unicode", analyzer="char_wb", ngram_range=(3, 5))),
    )
    index = tuple((vectorizer, vectorizer.fit_transform(texts)) for texts, vectorizer in channels)
    return index, index[1][1].sign().T


def topic_features(topics: list[dict], queries: list[str]) -> np.ndarray:
    """Return text similarity and term coverage features per query and candidate."""
    index, notes_terms = _topic_index(tuple(map(topic_text, topics)))
    queries = [query[:QUERY_LIMIT] for query in queries]
    query_vectors = [vectorizer.transform(queries) for vectorizer, _ in index]
    similarities = [
        (transformed @ documents.T).toarray()
        for transformed, (_, documents) in zip(query_vectors, index)
    ]
    notes_analyzer = index[1][0].build_analyzer()
    term_counts = np.asarray([max(1, len(set(notes_analyzer(query)))) for query in queries])
    coverage = (query_vectors[1].sign() @ notes_terms).toarray() / term_counts[:, None]
    return np.stack([*similarities, coverage], axis=-1)


@lru_cache(maxsize=1)
def _search_models() -> dict:
    artifact = joblib.load(MODEL_PATH)
    if artifact["features"] != FEATURES:
        raise ValueError("Topic model features differ from the index. Retrain the model.")
    return artifact


def rank_topics(topics: list[dict], query: str, unit: str, model_name: str) -> list[dict]:
    if not topics:
        return []
    artifact = _search_models()
    model = artifact["models"][model_name]
    cutoff = artifact["cutoffs"][model_name]
    features = topic_features(topics, [query])[0]
    scores = model.predict_proba(features)[:, 1]
    ranking = np.argsort(-scores, kind="stable")
    return [
        topics[index] for index in ranking
        if scores[index] >= cutoff and (unit == "All units" or topics[index]["unit"] == unit)
    ]
