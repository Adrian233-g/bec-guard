"""Cohorte v4: añade un refuerzo BEC declarado a validation/test sin tocar train."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from research.bec_training.external_benchmark import _sha
from research.bec_training.single_review import (
    SEED,
    _exclusive,
    _heuristic_groups,
    load_packet,
    read_source,
    sampled_ids,
)
from research.bec_training.triage_rules import RULE_VERSION, suggest

STATUS = "SINGLE_ANNOTATOR_SYNTHETIC_ENRICHED_PENDING"
COHORT_VERSION = "v4_enriched"
EXTENSION_GROUPS = 24
EXTENSION_VALIDATION = 12
BASE_STATUS = "SINGLE_ANNOTATOR_SYNTHETIC_PENDING"


def extension_ids(source: dict[str, dict], base_ids: set[str]) -> list[str]:
    candidates = {
        case_id: row
        for case_id, row in source.items()
        if row["source_label"] == "1"
        and suggest(row["subject"], row["body"]).bucket == "POSIBLE_BEC"
    }
    groups = _heuristic_groups(candidates)
    by_group: dict[str, list[str]] = {}
    for case_id, group in groups.items():
        by_group.setdefault(group, []).append(case_id)
    unused = sorted(group for group, ids in by_group.items() if not (set(ids) & base_ids))
    if len(unused) < EXTENSION_GROUPS:
        raise ValueError("Not enough unused BEC candidate groups")
    return [sorted(by_group[group])[0] for group in unused[:EXTENSION_GROUPS]]


def split_enriched(base_parts: dict, assignment: dict[str, str]) -> dict[str, list[str]]:
    parts = {part: list(ids) for part, ids in base_parts.items()}
    for case_id in sorted(assignment):
        parts[assignment[case_id]].append(case_id)
    return {part: sorted(ids) for part, ids in parts.items()}


def _selection(
    source: dict[str, dict],
    base_selection: dict,
    packet_sha256: str,
    add: list[str],
) -> dict:
    return {
        "status": STATUS,
        "source_sha256": base_selection["source_sha256"],
        "packet_sha256": packet_sha256,
        "selection_code_sha256": _sha(Path(__file__).with_name("single_review.py")),
        "extension_code_sha256": _sha(Path(__file__)),
        "base_selection_manifest_sha256": base_selection["base_selection_manifest_sha256"],
        "base_packet_sha256": base_selection["base_packet_sha256"],
        "seed": SEED,
        "extension_seed": SEED + 404,
        "cohort_version": COHORT_VERSION,
        "publisher_labels": {"0": "SYNTHETIC_BENIGN", "1": "GENERIC_PHISHING"},
        "phishing_to_annotate": base_selection["phishing_to_annotate"] + len(add),
        "publisher_benign": base_selection["publisher_benign"],
        "base_selected": base_selection["selected"],
        "extension_case_ids": add,
        "selected": [
            *base_selection["selected"],
            *[
                {
                    "case_id": case_id,
                    "source_label": "1",
                    "content_sha256": source[case_id]["content_sha256"],
                }
                for case_id in add
            ],
        ],
    }


def build(csv_path: Path, base_dir: Path, out_dir: Path) -> dict:
    source = read_source(csv_path)
    base_selection = json.loads((base_dir / "selection_manifest.json").read_text(encoding="utf-8"))
    base_triage = json.loads((base_dir / "triage_manifest.json").read_text(encoding="utf-8"))
    base_packet, base_digest = load_packet(base_dir / "blind_packet.jsonl")
    if (
        base_selection.get("status") != BASE_STATUS
        or base_selection.get("source_sha256") != _sha(csv_path)
        or base_selection.get("packet_sha256") != base_digest
        or base_triage.get("packet_sha256") != base_digest
    ):
        raise ValueError("Base cohort provenance does not match")
    base_ids = {record["case_id"] for record in base_selection["selected"]}
    add = extension_ids(source, base_ids)
    rows = {case_id: source[case_id] for case_id in base_ids}
    rows.update({case_id: source[case_id] for case_id in add})
    groups = _heuristic_groups(rows)
    if any(groups[case_id] != base_triage["groups"][case_id] for case_id in base_ids):
        raise ValueError("Extension changes an existing text group")
    sizes = Counter(groups.values())
    if any(sizes[groups[case_id]] != 1 for case_id in add):
        raise ValueError("Extension groups are not independent singletons")
    assignment = {
        case_id: "validation" if index < EXTENSION_VALIDATION else "test"
        for index, case_id in enumerate(add)
    }
    parts = split_enriched(base_triage["publisher_splits"], assignment)
    buckets = {
        case_id: suggest(row["subject"], row["body"]).bucket
        for case_id, row in rows.items()
        if row["source_label"] == "1"
    }
    required = sorted(
        case_id
        for part in ("validation", "test")
        for case_id in parts[part]
        if rows[case_id]["source_label"] == "1"
    )
    train_required = sorted(
        case_id
        for case_id in parts["train"]
        if rows[case_id]["source_label"] == "1" and buckets[case_id] != "OTRO_CLARO"
    )
    packet_rows = [
        {
            "case_id": row["case_id"],
            "subject": row["subject"],
            "body": row["body"],
            "content_sha256": row["content_sha256"],
        }
        for row in base_packet
    ] + [
        {
            "case_id": case_id,
            "subject": source[case_id]["subject"],
            "body": source[case_id]["body"],
            "content_sha256": source[case_id]["content_sha256"],
        }
        for case_id in add
    ]
    packet = ("\n".join(json.dumps(row, ensure_ascii=False) for row in packet_rows) + "\n").encode()
    digest = hashlib.sha256(packet).hexdigest()
    base_selection["base_selection_manifest_sha256"] = _sha(base_dir / "selection_manifest.json")
    base_selection["base_packet_sha256"] = base_digest
    selection = _selection(source, base_selection, digest, add)
    triage = {
        "status": "TRIAGE_REVIEW_PENDING",
        "source_sha256": selection["source_sha256"],
        "selection_manifest_sha256": "",
        "packet_sha256": digest,
        "code_sha256": _sha(Path(__file__)),
        "rules_code_sha256": _sha(Path(__file__).with_name("triage_rules.py")),
        "group_code_sha256": _sha(Path(__file__).with_name("single_review.py")),
        "seed": SEED,
        "rule_version": RULE_VERSION,
        "cohort_version": COHORT_VERSION,
        "base_triage_manifest_sha256": _sha(base_dir / "triage_manifest.json"),
        "base_publisher_splits": base_triage["publisher_splits"],
        "extension_assignment": assignment,
        "groups": groups,
        "publisher_splits": parts,
        "rule_buckets": buckets,
        "review_required": sorted({*required, *train_required}),
        "counts": {
            "publisher_splits": {
                part: dict(Counter(rows[case_id]["source_label"] for case_id in ids))
                for part, ids in parts.items()
            },
            "rule_buckets": dict(Counter(buckets.values())),
            "human_required": len(set(required) | set(train_required)),
            "train_rule_other_excluded": sum(
                buckets.get(case_id) == "OTRO_CLARO" for case_id in parts["train"]
            ),
        },
        "test_status": "SEALED_NOT_EVALUATED",
    }
    out_dir.mkdir(parents=True, exist_ok=False)
    _exclusive(out_dir / "blind_packet.jsonl", packet)
    _exclusive(
        out_dir / "selection_manifest.json",
        (json.dumps(selection, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    triage["selection_manifest_sha256"] = _sha(out_dir / "selection_manifest.json")
    _exclusive(
        out_dir / "triage_manifest.json",
        (json.dumps(triage, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return {
        "status": STATUS,
        "packet_sha256": digest,
        "extension": len(add),
        "validation_extension": sum(part == "validation" for part in assignment.values()),
        "test_extension": sum(part == "test" for part in assignment.values()),
        "phishing": len(packet_rows),
    }


def reconstruct(csv_path: Path, review_dir: Path) -> tuple[dict, dict[str, dict], str]:
    source = read_source(csv_path)
    selection = json.loads((review_dir / "selection_manifest.json").read_text(encoding="utf-8"))
    if (
        selection.get("status") != STATUS
        or selection.get("cohort_version") != COHORT_VERSION
        or selection.get("source_sha256") != _sha(csv_path)
        or selection.get("extension_code_sha256") != _sha(Path(__file__))
        or selection.get("selection_code_sha256")
        != _sha(Path(__file__).with_name("single_review.py"))
        or selection.get("seed") != SEED
    ):
        raise ValueError("Enriched selection provenance changed")
    original = sampled_ids(source, n_phish=2000, n_benign=1000)
    expected_base = [
        {
            "case_id": case_id,
            "source_label": label,
            "content_sha256": source[case_id]["content_sha256"],
        }
        for label in ("0", "1")
        for case_id in original[label]
    ]
    if selection.get("base_selected") != expected_base:
        raise ValueError("The original sample is not reproducible")
    base_ids = {record["case_id"] for record in selection["base_selected"]}
    add = extension_ids(source, base_ids)
    if add != selection["extension_case_ids"]:
        raise ValueError("Extension selection is not reproducible")
    expected = [
        *selection["base_selected"],
        *[
            {
                "case_id": case_id,
                "source_label": "1",
                "content_sha256": source[case_id]["content_sha256"],
            }
            for case_id in add
        ],
    ]
    if expected != selection["selected"]:
        raise ValueError("Selected rows changed")
    packet, digest = load_packet(review_dir / "blind_packet.jsonl")
    if digest != selection["packet_sha256"] or {row["case_id"] for row in packet} != {
        record["case_id"] for record in selection["selected"] if record["source_label"] == "1"
    }:
        raise ValueError("Blind packet differs from the enriched selection")
    if any(row["content_sha256"] != source[row["case_id"]]["content_sha256"] for row in packet):
        raise ValueError("Blind text differs from the source")
    base_packet = (
        "\n".join(json.dumps(row, ensure_ascii=False) for row in packet[:2000]) + "\n"
    ).encode()
    if hashlib.sha256(base_packet).hexdigest() != selection["base_packet_sha256"]:
        raise ValueError("Original blind packet changed")
    rows = {record["case_id"]: source[record["case_id"]] for record in selection["selected"]}
    return selection, rows, digest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--base-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.csv, args.base_dir, args.output_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
