"""Traslada decisiones humanas v3 a v4 conservando texto, revisor y fecha."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from research.bec_training.external_benchmark import _sha
from research.bec_training.single_review import Decision, _exclusive, load_decisions, load_packet


def migrate(base_dir: Path, enriched_dir: Path) -> dict:
    base_packet, base_digest = load_packet(base_dir / "blind_packet.jsonl")
    enriched_packet, enriched_digest = load_packet(enriched_dir / "blind_packet.jsonl")
    base = {row["case_id"]: row for row in base_packet}
    enriched = {row["case_id"]: row for row in enriched_packet}
    triage = json.loads((base_dir / "triage_manifest.json").read_text(encoding="utf-8"))
    extension = json.loads((enriched_dir / "triage_manifest.json").read_text(encoding="utf-8"))
    if (
        extension.get("cohort_version") != "v4_enriched"
        or extension.get("base_triage_manifest_sha256") != _sha(base_dir / "triage_manifest.json")
        or extension.get("base_publisher_splits") != triage["publisher_splits"]
        or not base.keys() <= enriched.keys()
        or any(enriched[case_id] != row for case_id, row in base.items())
    ):
        raise ValueError("Enriched cohort does not preserve the original blind sample and splits")
    base_decisions = load_decisions(
        base_dir / "single_annotations.jsonl", packet_sha256=base_digest
    )
    if len(base_decisions) != 791 or {item.reviewer_id for item in base_decisions.values()} != {
        "ADRIAN"
    }:
        raise ValueError("The expected 791 human decisions are not available")
    if any(
        case_id not in enriched or enriched[case_id]["content_sha256"] != item.content_sha256
        for case_id, item in base_decisions.items()
    ):
        raise ValueError("Decision text fingerprint differs from the enriched packet")
    migrated = {
        case_id: Decision.model_validate({**item.model_dump(), "packet_sha256": enriched_digest})
        for case_id, item in base_decisions.items()
    }
    if any(
        item.model_dump(exclude={"packet_sha256"})
        != migrated[case_id].model_dump(exclude={"packet_sha256"})
        for case_id, item in base_decisions.items()
    ):
        raise ValueError("Human decisions changed during migration")
    output = enriched_dir / "single_annotations.jsonl"
    contents = "".join(
        item.model_dump_json() + "\n"
        for item in sorted(migrated.values(), key=lambda decision: decision.case_id)
    )
    _exclusive(output, contents.encode("utf-8"))
    audit = {
        "status": "MIGRATED_BLIND_HUMAN_DECISIONS",
        "source_annotations_sha256": _sha(base_dir / "single_annotations.jsonl"),
        "source_packet_sha256": base_digest,
        "enriched_packet_sha256": enriched_digest,
        "migrated_annotations_sha256": _sha(output),
        "reviewer_id": "ADRIAN",
        "decisions": len(migrated),
        "labels": dict(Counter(item.label for item in migrated.values())),
    }
    _exclusive(
        enriched_dir / "annotation_migration.json",
        (json.dumps(audit, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", required=True, type=Path)
    parser.add_argument("--enriched-dir", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(migrate(args.base_dir, args.enriched_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
