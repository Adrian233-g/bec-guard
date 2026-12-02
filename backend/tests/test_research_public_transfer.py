"""Una transferencia externa exige fuente fijada, revisión ciega y doble pasada."""

import hashlib
from collections import Counter
from datetime import UTC, datetime

import pytest
from openpyxl import load_workbook

from research.bec_training import public_transfer_audit as audit
from research.bec_training import public_transfer_evaluate as evaluate
from research.bec_training import public_transfer_review as review
from research.bec_training.single_review import Decision, load_decisions


def _fixture(tmp_path, monkeypatch):
    directory = tmp_path / "external"
    directory.mkdir()
    source = {
        f"sample-{index:04d}": {
            "id": f"sample-{index:04d}",
            "source": "ai",
            "typology": "bec" if index < 144 else "phishing",
            "generator": "fixture-generator",
            "text": f"Controlled independent message {index}, invoice or account details.",
        }
        for index in range(293)
    }
    audit_data = {
        "primary_members_sha256": hashlib.sha256("\n".join(sorted(source)).encode()).hexdigest()
    }
    (directory / "audit_manifest.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(review, "_load_audit", lambda _directory: audit_data)
    monkeypatch.setattr(review, "_load_lure", lambda _directory: (source, Counter()))
    return directory


def _fill(path, items):
    book = load_workbook(path)
    for row in book["Pendientes"].iter_rows(min_row=2):
        if row[0].value in items:
            label = items[row[0].value]
            row[3].value = label
            row[4].value = "EXECUTIVE_IMPERSONATION" if label == "BEC" else None
            row[5].value = "Judgment based on the business request."
    book.save(path)


def test_near_groups_and_cross_study_overlap_are_text_based():
    texts = {
        "a": "CEO please approve urgent vendor wire transfer to the new bank account",
        "b": "CEO, please approve urgent vendor wire transfer to the new bank account!",
        "c": "The parcel delivery has been rescheduled to next week for you",
    }
    groups = audit._near_groups(texts)
    assert groups["a"] == groups["b"] != groups["c"]
    overlap = audit._external_overlap({"new": texts["b"]}, {"old": texts["a"]})
    assert overlap["external_exact"] == []
    assert overlap["external_near_including_exact"] == ["new"]


def test_blind_workbook_import_rejects_changed_text(tmp_path, monkeypatch):
    directory = _fixture(tmp_path, monkeypatch)
    result = review.prepare(directory)
    assert result["n_primary"] == 293 and result["n_repeat_planned"] == 30
    output = tmp_path / "pending.xlsx"
    assert review.export_workbook(directory, output)["pending"] == 293
    sheet = load_workbook(output)["Pendientes"]
    assert [cell.value for cell in sheet[1]] == list(review.HEADERS)
    assert "generator" not in review.HEADERS and "typology" not in review.HEADERS
    ids = [sheet.cell(row, 1).value for row in (2, 3)]
    _fill(output, {ids[0]: "BEC", ids[1]: "OTHER_PHISHING"})
    summary = review.import_workbook(directory, output)
    assert summary["new_decisions"] == 2 and not summary["written"]
    assert review.import_workbook(directory, output, write=True)["total_decisions"] == 2
    next_output = tmp_path / "still_pending.xlsx"
    assert review.export_workbook(directory, next_output)["pending"] == 291
    book = load_workbook(next_output)
    book["Pendientes"].cell(2, 2).value = "Changed body"
    book.save(next_output)
    with pytest.raises(ValueError, match="huella alterados|texto"):
        review.import_workbook(directory, next_output)


def test_repeat_review_preserves_first_decisions_and_freeze_waits_for_second(tmp_path, monkeypatch):
    directory = _fixture(tmp_path, monkeypatch)
    manifest = review.prepare(directory)
    packet, pinned = review._packet_and_manifest(directory)
    first = [
        Decision(
            reviewer_id="ADRIAN",
            packet_sha256=manifest["packet_sha256"],
            case_id=row["case_id"],
            content_sha256=row["content_sha256"],
            label="OTHER_PHISHING",
            rationale="Controlled technical fixture.",
            reviewed_at=datetime(2026, 11, 30, tzinfo=UTC),
        )
        for row in packet
    ]
    (directory / "single_annotations.jsonl").write_text(
        "".join(item.model_dump_json() + "\n" for item in first), encoding="utf-8"
    )
    repeat, pairs = evaluate._repeat_packet(packet, pinned)
    plan = {
        "repeat_packet_sha256": hashlib.sha256(evaluate._payload(repeat)).hexdigest(),
        "test_status": "EXTERNAL_NOT_SCORED",
    }
    monkeypatch.setattr(evaluate, "_plan", lambda _directory: (packet, pinned, plan))
    (directory / "analysis_plan.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="30 pinned blind repeat"):
        evaluate.freeze(directory)
    second = tmp_path / "second_pass.xlsx"
    assert evaluate.repeat_export(directory, second)["repeat_cases"] == 30
    assert set(pairs).isdisjoint({row["case_id"] for row in packet})
    _fill(second, {row["case_id"]: "OTHER_PHISHING" for row in repeat})
    assert evaluate.repeat_import(directory, second, write=True)["valid"] == 30
    frozen = evaluate.freeze(directory)
    assert frozen["agreement"] == {"same": 30, "total": 30}
    assert (
        len(
            load_decisions(
                directory / "single_annotations.jsonl", packet_sha256=manifest["packet_sha256"]
            )
        )
        == 293
    )
    with pytest.raises(ValueError, match="frozen"):
        evaluate.repeat_export(directory, tmp_path / "again.xlsx")
