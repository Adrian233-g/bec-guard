"""El refuerzo conserva las decisiones humanas y la separación de la muestra base."""

import hashlib
import json
from datetime import UTC, datetime

import pytest

from research.bec_training.cohort_extension import split_enriched
from research.bec_training.cohort_migration import migrate
from research.bec_training.external_benchmark import _sha
from research.bec_training.single_review import Decision, load_decisions, load_packet


def _packet(path, cases):
    rows = []
    for case_id, subject, body in cases:
        key = " ".join(f"{subject}\n{body}".casefold().split())
        rows.append(
            {
                "case_id": case_id,
                "subject": subject,
                "body": body,
                "content_sha256": hashlib.sha256(key.encode()).hexdigest(),
            }
        )
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
    )
    return rows, load_packet(path)[1]


def _cohorts(tmp_path):
    base = tmp_path / "v3"
    enriched = tmp_path / "v4"
    base.mkdir()
    enriched.mkdir()
    cases = [
        (f"K{index:06d}", f"Review {index}", f"Unmodified message {index}")
        for index in range(1, 792)
    ]
    original, base_digest = _packet(base / "blind_packet.jsonl", cases)
    _packet(
        enriched / "blind_packet.jsonl",
        cases + [("K000792", "New candidate", "Please review a company payment")],
    )
    splits = {
        "train": [row["case_id"] for row in original[:200]],
        "validation": [row["case_id"] for row in original[200:500]],
        "test": [row["case_id"] for row in original[500:]],
    }
    (base / "triage_manifest.json").write_text(
        json.dumps({"publisher_splits": splits}), encoding="utf-8"
    )
    (enriched / "triage_manifest.json").write_text(
        json.dumps(
            {
                "cohort_version": "v4_enriched",
                "base_publisher_splits": splits,
                "base_triage_manifest_sha256": _sha(base / "triage_manifest.json"),
            }
        ),
        encoding="utf-8",
    )
    reviewed_at = datetime(2026, 11, 29, tzinfo=UTC)
    decisions = [
        Decision(
            reviewer_id="ADRIAN",
            packet_sha256=base_digest,
            case_id=row["case_id"],
            content_sha256=row["content_sha256"],
            label="BEC" if index % 10 == 0 else "OTHER_PHISHING",
            bec_type="EXECUTIVE_IMPERSONATION" if index % 10 == 0 else None,
            rationale="Revisión humana preservada.",
            reviewed_at=reviewed_at,
        )
        for index, row in enumerate(original)
    ]
    (base / "single_annotations.jsonl").write_text(
        "".join(row.model_dump_json() + "\n" for row in decisions), encoding="utf-8"
    )
    return base, enriched, base_digest


def test_migration_retains_all_human_decisions_and_rejects_overwrite(tmp_path):
    base, enriched, base_digest = _cohorts(tmp_path)
    report = migrate(base, enriched)
    assert report["decisions"] == 791
    assert report["labels"] == {"BEC": 80, "OTHER_PHISHING": 711}
    source = load_decisions(base / "single_annotations.jsonl", packet_sha256=base_digest)
    migrated = load_decisions(
        enriched / "single_annotations.jsonl", packet_sha256=report["enriched_packet_sha256"]
    )
    assert source.keys() == migrated.keys()
    assert all(
        item.model_dump(exclude={"packet_sha256"})
        == migrated[case_id].model_dump(exclude={"packet_sha256"})
        for case_id, item in source.items()
    )
    assert not (enriched / "frozen_manifest.json").exists()
    with pytest.raises(FileExistsError):
        migrate(base, enriched)


def test_migration_rejects_changed_original_text(tmp_path):
    base, enriched, _digest = _cohorts(tmp_path)
    packet = enriched / "blind_packet.jsonl"
    rows = [json.loads(line) for line in packet.read_text(encoding="utf-8").splitlines()]
    rows[0]["body"] = "Different message with valid fingerprint"
    key = " ".join(f"{rows[0]['subject']}\n{rows[0]['body']}".casefold().split())
    rows[0]["content_sha256"] = hashlib.sha256(key.encode()).hexdigest()
    packet.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    with pytest.raises(ValueError, match="preserve the original blind sample"):
        migrate(base, enriched)


def test_enriched_split_preserves_base_allocation_and_assigns_new_groups():
    base = {"train": ["K000001"], "validation": ["K000002"], "test": ["K000003"]}
    assignment = {"K000005": "test", "K000004": "validation"}
    assert split_enriched(base, assignment) == {
        "train": ["K000001"],
        "validation": ["K000002", "K000004"],
        "test": ["K000003", "K000005"],
    }
    assert base["validation"] == ["K000002"]
