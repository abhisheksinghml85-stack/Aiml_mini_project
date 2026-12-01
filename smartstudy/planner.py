"""Small, explainable study scheduler.

This module uses transparent rules, not a trained proficiency predictor. A
confidence rating is a student's self-report and never becomes an exam score.
"""

from __future__ import annotations

import math
from collections.abc import Sequence


MAX_STUDY_MINUTES = 1440
FULL_MATERIAL_MINUTES = 40
EXTENDED_MATERIAL_MINUTES = 120


def _positive_integer(value: object, label: str, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{label} must be a positive whole number.")
    if maximum is not None and value > maximum:
        raise ValueError(f"{label} must be no more than {maximum}.")
    return value


def _validate_catalogue(topics: Sequence[dict]) -> tuple[dict[str, dict], list[str]]:
    if not topics:
        raise ValueError("This subject has no configured topics.")
    by_id: dict[str, dict] = {}
    subjects: set[str] = set()
    for topic in topics:
        topic_id = topic.get("id")
        if not isinstance(topic_id, str) or not topic_id.strip():
            raise ValueError("Every topic must have an ID.")
        if topic_id in by_id:
            raise ValueError(f"Duplicate topic ID: {topic_id}.")
        if not isinstance(topic.get("subject"), str) or not topic["subject"]:
            raise ValueError(f"Topic {topic_id} has no subject.")
        if not isinstance(topic.get("name"), str) or not topic["name"]:
            raise ValueError(f"Topic {topic_id} has no name.")
        _positive_integer(topic.get("difficulty"), "Topic difficulty", 5)
        _positive_integer(topic.get("full_minutes"), "Configured study duration")
        deps = topic.get("prerequisites", [])
        if not isinstance(deps, list) or any(not isinstance(x, str) for x in deps):
            raise ValueError(f"Prerequisites for {topic_id} must be a list of IDs.")
        if len(deps) != len(set(deps)):
            raise ValueError(f"Duplicate prerequisites for {topic_id}.")
        by_id[topic_id] = topic
        subjects.add(topic["subject"])
    if len(subjects) != 1:
        raise ValueError("Use topics from one subject only; subject data cannot be mixed.")
    for topic_id, topic in by_id.items():
        for dep in topic.get("prerequisites", []):
            if dep not in by_id:
                raise ValueError(f"Missing prerequisite {dep} for {topic_id}.")

    # Kahn's algorithm catches every cycle, even outside the current selection.
    pending = {key: set(value.get("prerequisites", [])) for key, value in by_id.items()}
    order: list[str] = []
    while pending:
        ready = sorted(key for key, deps in pending.items() if not deps)
        if not ready:
            raise ValueError("The topic catalogue contains a prerequisite cycle.")
        for key in ready:
            order.append(key)
            pending.pop(key)
        for deps in pending.values():
            deps.difference_update(ready)
    return by_id, order


def _study_parts(minutes: int, confidence: int | None) -> dict[str, int]:
    """Divide one block into learning, practice and recall without adding time."""
    if minutes == 1:
        return {"learn": 1, "practice": 0, "recall": 0}
    if minutes == 2:
        return {"learn": 1, "practice": 0, "recall": 1}
    learn_fraction = 0.60 if confidence is None or confidence <= 2 else 0.45
    learn = max(1, int(minutes * learn_fraction))
    practice = max(1, int(minutes * (0.25 if learn_fraction == 0.60 else 0.35)))
    recall = minutes - learn - practice
    if recall < 1:
        learn -= 1 - recall
        recall = 1
    return {"learn": learn, "practice": practice, "recall": recall}


def build_plan(
    topics: list[dict],
    selected_ids: list[str],
    confidence: dict[str, int],
    budget_minutes: int,
    known_prerequisites: bool = False,
    *,
    rapid_review: bool = False,
    cover_full_material: bool = False,
) -> dict:
    """Create a deterministic, prerequisite-aware revision plan.

    Selected-topic priority = 0.75 * (5 - confidence)/4
                            + 0.25 * (difficulty - 1)/4.
    Prerequisites inherit their most urgent selected descendant's priority.
    The scheduler first fits complete minimum-size topic/dependency groups,
    then fits useful remaining prerequisite blocks, then distributes spare
    minutes. This is a transparent heuristic, not an optimal scheduling claim.
    """
    budget = _positive_integer(budget_minutes, "Study time", MAX_STUDY_MINUTES)
    if not isinstance(known_prerequisites, bool):
        raise ValueError("Prerequisite familiarity must be true or false.")
    by_id, catalogue_order = _validate_catalogue(topics)
    if not isinstance(selected_ids, list) or not selected_ids:
        raise ValueError("Select at least one topic.")
    if any(not isinstance(key, str) or key not in by_id for key in selected_ids):
        raise ValueError("One or more selected topics do not belong to this subject.")
    if len(selected_ids) != len(set(selected_ids)):
        raise ValueError("Select each topic only once.")
    if not isinstance(confidence, dict):
        raise ValueError("Provide a confidence rating for each selected topic.")
    for key, value in confidence.items():
        if key not in by_id:
            raise ValueError("A confidence rating belongs to a different or unknown topic.")
        _positive_integer(value, "Confidence", 5)
    if any(key not in confidence for key in selected_ids):
        raise ValueError("Provide confidence from 1 to 5 for every selected topic.")

    selected = set(selected_ids)
    ancestors: dict[str, set[str]] = {}
    for key in catalogue_order:
        ancestors[key] = set(by_id[key].get("prerequisites", []))
        for dep in by_id[key].get("prerequisites", []):
            ancestors[key].update(ancestors[dep])
    required = set(selected)
    if not (known_prerequisites or rapid_review):
        for key in selected:
            required.update(ancestors[key])

    minimum = {
        key: min(1 if rapid_review or (cover_full_material and key in selected) else 5 if key in selected else 3, by_id[key]["full_minutes"])
        for key in required
    }
    desired: dict[str, int] = {}
    for key in required:
        full = by_id[key]["full_minutes"]
        factor = (1.15 - 0.10 * (confidence[key] - 1)) if key in selected else 0.50
        desired[key] = max(minimum[key], math.ceil(full * factor))
        if cover_full_material and key in selected:
            desired[key] = max(desired[key], full, EXTENDED_MATERIAL_MINUTES)

    background_in_notes = cover_full_material and required != selected and budget < sum(desired.values())
    if background_in_notes:
        # Add separate prerequisite blocks only once they can fit alongside
        # the full selected-topic blocks. More time cannot shorten a target.
        required = selected

    # Preserve the dependency order between selected topics in rapid reviews too.
    dependencies = {key: ancestors[key] & required for key in required}
    priorities: dict[str, float] = {}
    for key in selected:
        gap = (5 - confidence[key]) / 4
        difficulty = (by_id[key]["difficulty"] - 1) / 4
        priorities[key] = 0.75 * gap + 0.25 * difficulty
    for key in required - selected:
        priorities[key] = max(
            priorities[target] for target in selected if key in ancestors[target]
        )
    selected_position = {key: index for index, key in enumerate(selected_ids)}

    def rank(key: str) -> tuple:
        return (-priorities[key], selected_position.get(key, len(selected_ids)), key)

    # Deterministic topological order with priority-based choice among ready nodes.
    ordered: list[str] = []
    remaining_ids = set(required)
    while remaining_ids:
        ready = [key for key in remaining_ids if dependencies[key].issubset(ordered)]
        key = min(ready, key=rank)
        ordered.append(key)
        remaining_ids.remove(key)

    allocated: dict[str, int] = {}
    remaining_minutes = budget
    # First try to fit a target together with all prerequisites it still needs.
    for target in sorted(selected, key=rank):
        group = [
            key for key in ordered
            if key not in allocated and (key == target or key in dependencies[target])
        ]
        cost = sum(minimum[key] for key in group)
        if cost <= remaining_minutes:
            for key in group:
                allocated[key] = minimum[key]
            remaining_minutes -= cost

    # If a full group does not fit, use only feasible foundations. Never skip
    # a required prerequisite to squeeze its dependent into the plan.
    for key in ordered:
        if key not in allocated and dependencies[key].issubset(allocated):
            if minimum[key] <= remaining_minutes:
                allocated[key] = minimum[key]
                remaining_minutes -= minimum[key]

    # Distribute whole spare minutes; requested topics get more weight than
    # prerequisite refreshers. Stop at configured duration-based targets.
    while remaining_minutes:
        candidates = [key for key in allocated if allocated[key] < desired[key]]
        if not candidates:
            break

        def benefit(key: str) -> tuple:
            weight = (1 + 2 * priorities[key]) if key in selected else (0.45 + priorities[key] / 2)
            return (weight / (allocated[key] + 1), priorities[key], -ordered.index(key))

        key = max(candidates, key=benefit)
        allocated[key] += 1
        remaining_minutes -= 1

    items: list[dict] = []
    for key in ordered:
        if key not in allocated:
            continue
        topic = by_id[key]
        minutes = allocated[key]
        rating = confidence.get(key) if key in selected else None
        if key in selected:
            reason = (
                f"Self-rated confidence {rating}/5 and configured difficulty "
                f"{topic['difficulty']}/5 determine priority."
            )
        else:
            dependent_names = [by_id[x]["name"] for x in selected_ids if key in ancestors[x]]
            reason = (
                f"Prerequisite refresher for {', '.join(dependent_names[:2])}"
                f"{' and other selected topics' if len(dependent_names) > 2 else ''}. "
                "No confidence rating was supplied for this prerequisite."
            )
        full = topic["full_minutes"]
        fraction = minutes / full
        depth = "Quick recap" if fraction < 0.40 else "Core revision" if fraction < 0.80 else "Detailed revision"
        reason += f" {minutes} minutes allocated; the catalogue suggests about {full} minutes for a fuller pass."
        items.append({
            "topic_id": key,
            "name": topic["name"],
            "sequence": len(items) + 1,
            "minutes": minutes,
            "confidence": rating,
            "is_prerequisite": key not in selected,
            "priority": round(priorities[key], 4),
            "reason": reason,
            "depth": depth,
            "parts": _study_parts(minutes, rating),
            "estimated_full_minutes": full,
        })

    deferred = []
    for key in ordered:
        if key in allocated:
            continue
        missing = [by_id[dep]["name"] for dep in ordered if dep in dependencies[key] and dep not in allocated]
        if missing:
            reason = f"Needs {', '.join(missing[:3])}{' and other prerequisites' if len(missing) > 3 else ''} first; the time budget cannot fit this dependency group."
        else:
            reason = f"At least {minimum[key]} minutes are needed for a useful revision block; the remaining budget cannot fit it."
        deferred.append({"topic_id": key, "name": by_id[key]["name"], "reason": reason})

    assumptions = [
        "Confidence is self-reported, not a measured quiz result or proof of mastery.",
        "These are revision estimates. Finishing a scheduled block does not prove that a prerequisite has been mastered.",
    ]
    if rapid_review:
        assumptions.append("This quick review uses the available time for selected topics and skips unselected refreshers.")
    elif background_in_notes:
        assumptions.append("Selected topics get the available study time first. Longer blocks add related material within the notes.")
    elif known_prerequisites:
        assumptions.append("You marked unselected prerequisites as already familiar. They are not allocated study time.")
    else:
        assumptions.append("Unrated prerequisite topics receive brief refreshers; their confidence stays unassessed.")
    return {
        "subject_code": topics[0]["subject"],
        "budget_minutes": budget,
        "allocated_minutes": sum(item["minutes"] for item in items),
        "remaining_minutes": remaining_minutes,
        "items": items,
        "deferred": deferred,
        "assumptions": assumptions,
    }
