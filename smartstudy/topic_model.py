"""Score how well a catalogue topic answers a free-text study query."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

MODEL_PATH = Path(__file__).with_name("topic_models.joblib")
REPORT_PATH = Path(__file__).with_name("topic_model.json")
FEATURES = (
    "name_words", "notes_words", "name_characters", "notes_term_coverage",
    "extended_notes_words", "extended_notes_characters", "explanation_words", "explanation_characters",
)
QUERY_LIMIT = 120
DEFAULT_TOPIC_MODEL = "logistic_regression"
TOPIC_MODELS = {
    DEFAULT_TOPIC_MODEL: "Logistic Regression",
    "decision_tree": "Decision Tree",
    "random_forest": "Random Forest",
}


def topic_text(topic: dict) -> tuple[str, str, tuple[str, ...]]:
    names = " ".join([topic["name"], *topic["aliases"]])
    notes = " ".join([topic["summary"], *topic["key_points"]])
    explanations = tuple(
        row["body"] for row in (topic.get("explanations") or ())
        if isinstance(row, dict) and isinstance(row.get("body"), str) and row["body"].strip()
    )
    return names, notes, explanations


@lru_cache(maxsize=16)
def _topic_index(documents: tuple[tuple[str, str], ...]) -> tuple:
    names, notes, explanations = zip(*documents)
    channels = (
        (names, TfidfVectorizer(strip_accents="unicode", ngram_range=(1, 2))),
        (notes, TfidfVectorizer(strip_accents="unicode", stop_words="english")),
        (names, TfidfVectorizer(strip_accents="unicode", analyzer="char_wb", ngram_range=(3, 5))),
    )
    index = tuple((vectorizer, vectorizer.fit_transform(texts)) for texts, vectorizer in channels)
    extended_notes = [" ".join((text, *sections)) for text, sections in zip(notes, explanations)]
    # Use explanations as searchable reference text and keep labelled prompts outside the index.
    sections_by_topic = [sections or (text,) for text, sections in zip(notes, explanations)]
    passages = [section for sections in sections_by_topic for section in sections]
    offsets = np.cumsum([0, *(len(sections) for sections in sections_by_topic)])
    extended_channels = (
        TfidfVectorizer(strip_accents="unicode", stop_words="english", ngram_range=(1, 2)),
        TfidfVectorizer(strip_accents="unicode", analyzer="char_wb", ngram_range=(3, 5)),
    )
    extended_index = tuple(
        (encoder, encoder.fit_transform(extended_notes), encoder.transform(passages))
        for encoder in extended_channels
    )
    return index, index[1][1].sign().T, extended_index, offsets


def topic_features(topics: list[dict], queries: list[str]) -> np.ndarray:
    """Return text similarity and term coverage features per query and candidate."""
    index, notes_terms, extended_index, offsets = _topic_index(tuple(map(topic_text, topics)))
    queries = [query[:QUERY_LIMIT] for query in queries]
    query_vectors = [vectorizer.transform(queries) for vectorizer, _ in index]
    similarities = [
        (transformed @ documents.T).toarray()
        for transformed, (_, documents) in zip(query_vectors, index)
    ]
    notes_analyzer = index[1][0].build_analyzer()
    term_counts = np.asarray([max(1, len(set(notes_analyzer(query)))) for query in queries])
    coverage = (query_vectors[1].sign() @ notes_terms).toarray() / term_counts[:, None]
    extended_similarities, best_passages = [], []
    for vectorizer, extended, passages in extended_index:
        query_vectors = vectorizer.transform(queries)
        extended_similarities.append((query_vectors @ extended.T).toarray())
        passage_scores = (query_vectors @ passages.T).toarray()
        best_passages.append(np.maximum.reduceat(passage_scores, offsets[:-1], axis=1))
    return np.stack([*similarities, coverage, *extended_similarities, *best_passages], axis=-1)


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
