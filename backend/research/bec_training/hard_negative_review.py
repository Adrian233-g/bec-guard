"""Prospective human train sample and BEC-vs-other-phishing freeze.

The original packet, source split, and all existing ADRIAN decisions stay intact.
No model score or test prediction is consulted while choosing the train sample.
"""

import argparse
import json
import random
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from research.bec_training.external_benchmark import _sha
from research.bec_training.single_review import SEED, _exclusive, load_decisions
from research.bec_training.weak_supervision import _inputs, _plan

INITIAL_TRAIN = 200
EXTRA_BATCH = 50


def train_queue(triage: dict, weak: dict) -> list[str]:
    """Fix all potential train extensions in advance using text-only buckets."""
    train = set(triage["publisher_splits"]["train"]) & set(triage["rule_buckets"])
    bec = sorted(set(weak["weak_train_bec"]) & train)
    if len(bec) < 40 or len(bec) >= INITIAL_TRAIN:
        raise ValueError("Train candidate count cannot support a hard-negative sample")
    buckets = triage["rule_buckets"]
    uncertain = sorted(case_id for case_id in train if buckets.get(case_id) == "DUDOSO")
    clear = sorted(case_id for case_id in train if buckets.get(case_id) == "OTRO_CLARO")
    rng = random.Random(SEED + 2025)
    rng.shuffle(uncertain)
    rng.shuffle(clear)
    uncertain_count = min(100, len(uncertain), INITIAL_TRAIN - len(bec))
    clear_count = INITIAL_TRAIN - len(bec) - uncertain_count
    if clear_count > len(clear):
        uncertain_count += clear_count - len(clear)
        clear_count = len(clear)
    if uncertain_count > len(uncertain) or clear_count < 40:
        raise ValueError("Too few negative train examples for the predetermined strata")
    initial = bec + uncertain[:uncertain_count] + clear[:clear_count]
    remaining = uncertain[uncertain_count:] + clear[clear_count:]
    rng.shuffle(remaining)
    if len(set(initial + remaining)) != len(train) or len(initial) != INITIAL_TRAIN:
        raise ValueError("Train review does not cover the original train phishing split")
    return initial + remaining


def prepare(csv_path: Path, review_dir: Path) -> dict:
    triage, rows, digest, drafts = _inputs(csv_path, review_dir)
    required, weak_bec = _plan(triage, rows, drafts)
    weak_path = review_dir / "weak_train_manifest.json"
    weak = json.loads(weak_path.read_text(encoding="utf-8"))
    if (
        weak.get("status") != "WEAK_TRAIN_HUMAN_EVAL_PENDING"
        or weak.get("packet_sha256") != digest
        or weak.get("review_required") != required
        or weak.get("weak_train_bec") != weak_bec
    ):
        raise ValueError("Original evaluation or weak-training allocation changed")
    previous = load_decisions(review_dir / "single_annotations.jsonl", packet_sha256=digest)
    splits = triage["publisher_splits"]
    if not set(previous) <= set(required) | set(splits["train"]):
        raise ValueError("Unexpected train reviews predate the new train sample")
    report = {
        "status": "HARD_NEGATIVE_TRAIN_REVIEW_PENDING",
        "source_sha256": triage["source_sha256"],
        "packet_sha256": digest,
        "triage_manifest_sha256": _sha(review_dir / "triage_manifest.json"),
        "weak_train_manifest_sha256": _sha(weak_path),
        "code_sha256": _sha(Path(__file__)),
        "seed": SEED + 2025,
        "initial_train": INITIAL_TRAIN,
        "extra_batch": EXTRA_BATCH,
        "train_review_queue": train_queue(triage, weak),
        "human_evaluation_required": required,
        "prior_human_decisions_observed": len(previous),
        "prior_labels_by_split": {
            part: dict(
                Counter(previous[case_id].label for case_id in splits[part] if case_id in previous)
            )
            for part in ("validation", "test")
        },
        "test_status": "SEALED_NOT_EVALUATED",
    }
    _exclusive(
        review_dir / "hard_negative_plan.json",
        (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return {"status": report["status"], "train_initial": INITIAL_TRAIN, "evaluation": len(required)}


def reviewed_train_prefix(queue: list[str], decisions: dict) -> list[str]:
    indexes = [index for index, case_id in enumerate(queue) if case_id in decisions]
    count = max(INITIAL_TRAIN, ((max(indexes, default=-1) // EXTRA_BATCH) + 1) * EXTRA_BATCH)
    if count > len(queue):
        count = len(queue)
    if any(case_id not in decisions for case_id in queue[:count]):
        missing = sum(case_id not in decisions for case_id in queue[:count])
        raise ValueError(f"Complete {missing} train reviews")
    return queue[:count]


def freeze(csv_path: Path, review_dir: Path) -> dict:
    triage, rows, digest, drafts = _inputs(csv_path, review_dir)
    required, weak_bec = _plan(triage, rows, drafts)
    plan_path = review_dir / "hard_negative_plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    weak_path = review_dir / "weak_train_manifest.json"
    weak = json.loads(weak_path.read_text(encoding="utf-8"))
    if (
        plan.get("status") != "HARD_NEGATIVE_TRAIN_REVIEW_PENDING"
        or plan.get("source_sha256") != triage["source_sha256"]
        or plan.get("packet_sha256") != digest
        or plan.get("triage_manifest_sha256") != _sha(review_dir / "triage_manifest.json")
        or plan.get("weak_train_manifest_sha256") != _sha(weak_path)
        or plan.get("code_sha256") != _sha(Path(__file__))
        or plan.get("human_evaluation_required") != required
        or weak.get("weak_train_bec") != weak_bec
        or plan.get("train_review_queue") != train_queue(triage, weak)
        or plan.get("initial_train") != INITIAL_TRAIN
        or plan.get("extra_batch") != EXTRA_BATCH
    ):
        raise ValueError("Hard-negative plan changed after it was pinned")
    decisions = load_decisions(review_dir / "single_annotations.jsonl", packet_sha256=digest)
    if not set(required) <= decisions.keys():
        missing = len(set(required) - decisions.keys())
        raise ValueError(f"Complete {missing} human evaluation labels")
    train_ids = reviewed_train_prefix(plan["train_review_queue"], decisions)
    if set(decisions) != set(required) | set(train_ids):
        raise ValueError("Annotations outside the fixed train and evaluation cohorts")
    if {item.reviewer_id for item in decisions.values()} != {"ADRIAN"} or any(
        rows[case_id]["content_sha256"] != item.content_sha256
        for case_id, item in decisions.items()
    ):
        raise ValueError("Human decisions do not match reviewer or packet")
    usable = {
        case_id: {**row, "label": "LEGITIMATE"}
        for case_id, row in rows.items()
        if row["source_label"] == "0"
    }
    usable.update(
        {
            case_id: {**rows[case_id], "label": decisions[case_id].label}
            for case_id in [*train_ids, *required]
            if decisions[case_id].label in {"BEC", "OTHER_PHISHING"}
        }
    )
    splits = {
        part: sorted(case_id for case_id in ids if case_id in usable)
        for part, ids in triage["publisher_splits"].items()
    }
    counts = {
        part: Counter(usable[case_id]["label"] for case_id in ids) for part, ids in splits.items()
    }
    minimums = {
        "train": (10, 80, 300),
        "validation": (10, 50, 50),
        "test": (20, 100, 100),
    }
    if any(
        any(
            counts[part][label] < minimum
            for label, minimum in zip(("BEC", "OTHER_PHISHING", "LEGITIMATE"), targets, strict=True)
        )
        for part, targets in minimums.items()
    ):
        raise ValueError("Insufficient human BEC/other-phishing labels by split; no test opened")
    frozen = {
        "status": "SINGLE_ANNOTATOR_HARD_NEGATIVES_FROZEN",
        "created_at": datetime.now(UTC).isoformat(),
        "source_sha256": triage["source_sha256"],
        "selection_manifest_sha256": _sha(review_dir / "selection_manifest.json"),
        "triage_manifest_sha256": _sha(review_dir / "triage_manifest.json"),
        "hard_negative_plan_sha256": _sha(plan_path),
        "packet_sha256": digest,
        "annotations_sha256": _sha(review_dir / "single_annotations.jsonl"),
        "reviewer_id": "ADRIAN",
        "code_sha256": _sha(Path(__file__).with_name("single_review.py")),
        "hard_negative_code_sha256": _sha(Path(__file__)),
        "training_code_sha256": _sha(Path(__file__).with_name("single_review_training.py")),
        "seed": SEED,
        "cohort_version": triage.get("cohort_version", "v3"),
        "annotation_method": "HUMAN_TRAIN_VALIDATION_TEST_BEC_VS_OTHER_PHISHING",
        "benign_method": "PUBLISHER_SYNTHETIC_LABEL_0_NOT_REVIEWED",
        "label_sources": {
            "human_train": dict(counts["train"]),
            "human_validation": dict(counts["validation"]),
            "human_test": dict(counts["test"]),
            "publisher_benign": 1000,
            "weak_train_candidates_reviewed_not_AUTOMATIC_GROUND_TRUTH": len(weak_bec),
        },
        "group_method": triage.get("group_method", "HEURISTIC_TEXT_GROUPS_FROM_TRIAGE"),
        "counts": dict(Counter(row["label"] for row in usable.values())),
        "excluded_uncertain": sum(item.label == "UNCERTAIN" for item in decisions.values()),
        "groups": {case_id: triage["groups"][case_id] for case_id in usable},
        "splits": splits,
        "train_reviewed": train_ids,
        "evaluation_reviewed": required,
        "test_status": "SEALED_NOT_EVALUATED",
        "real_world_validity": "NOT_ESTABLISHED",
        "assist_eligible": False,
    }
    _exclusive(
        review_dir / "frozen_manifest.json",
        (json.dumps(frozen, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return {key: frozen[key] for key in ("status", "counts", "test_status")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "freeze"))
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--review-dir", required=True, type=Path)
    args = parser.parse_args()
    report = (
        prepare(args.csv, args.review_dir)
        if args.operation == "prepare"
        else freeze(args.csv, args.review_dir)
    )
    print(json.dumps(report))


if __name__ == "__main__":
    main()
