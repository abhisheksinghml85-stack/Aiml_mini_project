"""Compare three supervised models and save their fitted topic rankers."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, train_test_split
from sklearn.tree import DecisionTreeClassifier

from smartstudy.catalog import load_catalog
from smartstudy.topic_model import DEFAULT_TOPIC_MODEL, FEATURES, MODEL_PATH, REPORT_PATH, topic_features

SEED = 42
ORIGINAL_FEATURE_COUNT = 4
MODEL_CUTOFFS = {
    "logistic_regression": 0.73,
    "decision_tree": 0.85,
    "random_forest": 0.72,
}


def labelled_queries(topics: list[dict]) -> tuple[list[str], np.ndarray]:
    queries = []
    targets = []
    for index, topic in enumerate(topics):
        examples = [
            topic["check_question"],
            *(row["question"] for row in topic.get("practice_questions", [])),
            topic.get("worked_example", {}).get("problem", ""),
        ]
        for query in dict.fromkeys(example.strip() for example in examples):
            if query:
                queries.append(query)
                targets.append(index)
    return queries, np.asarray(targets)


def training_pairs(groups: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    examples = np.concatenate([features.reshape(-1, features.shape[-1]) for features, _ in groups])
    labels = np.concatenate([
        (targets[:, None] == np.arange(features.shape[1])).ravel()
        for features, targets in groups
    ])
    return examples, labels


def fit_models(groups: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    examples, labels = training_pairs(groups)
    models = {
        "logistic_regression": LogisticRegression(class_weight="balanced"),
        "decision_tree": DecisionTreeClassifier(
            max_depth=5, min_samples_leaf=12, class_weight="balanced", random_state=SEED,
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=48, max_depth=7, min_samples_leaf=25, max_features="sqrt",
            class_weight="balanced", random_state=SEED, n_jobs=2,
        ),
    }
    return {name: model.fit(examples, labels) for name, model in models.items()}


def ranking_metrics(scored_groups: list[tuple[np.ndarray, np.ndarray]], cutoff: float = 0.0) -> dict:
    ranks, accepted = [], []
    for scores, targets in scored_groups:
        order = np.argsort(-scores, axis=1, kind="stable")
        ranks.extend(np.argmax(order == targets[:, None], axis=1))
        accepted.extend(scores[np.arange(len(targets)), targets] >= cutoff)
    ranks = np.asarray(ranks)
    return {
        "top_1": round(float(np.mean(ranks == 0)), 4),
        "top_3": round(float(np.mean(ranks < 3)), 4),
        "top_3_at_cutoff": round(float(np.mean((ranks < 3) & accepted)), 4),
    }


def evaluate(models: dict, test: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    notes_column = FEATURES.index("notes_words")
    metrics = {
        "tfidf_notes": ranking_metrics([(features[:, :, notes_column], targets) for features, targets in test]),
    }
    for name, model in models.items():
        scored = []
        for features, targets in test:
            probabilities = model.predict_proba(features.reshape(-1, len(FEATURES)))[:, 1]
            scored.append((probabilities.reshape(features.shape[:2]), targets))
        metrics[name] = ranking_metrics(scored, MODEL_CUTOFFS[name])
    return metrics


def validate_features(train: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    """Compare feature sets with grouped folds inside the training portion."""
    splits = [list(GroupKFold(n_splits=3).split(features, groups=targets)) for features, targets in train]
    results = {}
    for name, count in (("original_features", ORIGINAL_FEATURE_COUNT), ("expanded_features", len(FEATURES))):
        scored = []
        for fold in range(3):
            groups = [
                (features[folds[fold][0], :, :count], targets[folds[fold][0]])
                for (features, targets), folds in zip(train, splits)
            ]
            examples, labels = training_pairs(groups)
            model = LogisticRegression(class_weight="balanced").fit(examples, labels)
            for (features, targets), folds in zip(train, splits):
                rows = folds[fold][1]
                candidates = features[rows, :, :count]
                scores = model.predict_proba(candidates.reshape(-1, count))[:, 1]
                scored.append((scores.reshape(candidates.shape[:2]), targets[rows]))
        results[name] = ranking_metrics(scored, MODEL_CUTOFFS[DEFAULT_TOPIC_MODEL])
    return results


def main() -> None:
    train, test, all_groups = [], [], []
    topic_count = 0
    for catalog in load_catalog():
        topics = catalog["topics"]
        queries, targets = labelled_queries(topics)
        features = topic_features(topics, queries)
        # Split by the source topic of each question, using the same subject index throughout.
        train_topics, test_topics = train_test_split(np.arange(len(topics)), test_size=0.2, random_state=SEED)
        train_rows = np.isin(targets, train_topics)
        test_rows = np.isin(targets, test_topics)
        train.append((features[train_rows], targets[train_rows]))
        test.append((features[test_rows], targets[test_rows]))
        all_groups.append((features, targets))
        topic_count += len(topics)

    validation = validate_features(train)
    metrics = evaluate(fit_models(train), test)
    models = fit_models(all_groups)
    artifact = {
        "features": FEATURES,
        "models": models,
        "cutoffs": MODEL_CUTOFFS,
    }
    report = {
        "default_model": DEFAULT_TOPIC_MODEL,
        "features": list(FEATURES),
        "catalogue_topics": topic_count,
        "training_queries": sum(len(targets) for _, targets in train),
        "held_out_queries": sum(len(targets) for _, targets in test),
        "fitted_queries": sum(len(targets) for _, targets in all_groups),
        "fitted_pairs": sum(features.shape[0] * features.shape[1] for features, _ in all_groups),
        "score_cutoffs": MODEL_CUTOFFS,
        "training_feature_validation": validation,
        "holdout_metrics": metrics,
    }
    contents = json.dumps(report, indent=2) + "\n"
    with TemporaryDirectory(dir=MODEL_PATH.parent) as temp_dir:
        temporary_model = Path(temp_dir) / MODEL_PATH.name
        temporary_report = Path(temp_dir) / REPORT_PATH.name
        joblib.dump(artifact, temporary_model, compress=3)
        temporary_report.write_text(contents, encoding="utf-8")
        temporary_model.replace(MODEL_PATH)
        temporary_report.replace(REPORT_PATH)
    print(contents, end="")


if __name__ == "__main__":
    main()
