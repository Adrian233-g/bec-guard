"""El intercambio Excel conserva el ciego, valida hashes y escribe decisiones."""

import hashlib
import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from research.bec_training.review_workbook import export_workbook, import_workbook


def _hash(subject: str, body: str) -> str:
    key = " ".join(f"{subject}\n{body}".casefold().split())
    return hashlib.sha256(key.encode()).hexdigest()


def _study(tmp_path: Path) -> Path:
    review = tmp_path / "review"
    review.mkdir()
    cases = {
        "K000001": ("Invoice wire", "CEO asks to change the bank account today.", "validation"),
        "K000002": ("Password reset", "Verify your personal account credentials.", "validation"),
        "K000003": ("Delivery failed", "Confirm your address to receive the parcel.", "test"),
        "K000004": ("Vendor payment", "Supplier requests an urgent wire transfer.", "train"),
        "K000005": ("Team lunch", "Menu for the monthly meeting.", "train"),
    }
    rows = [
        {
            "case_id": case_id,
            "subject": subject,
            "body": body,
            "content_sha256": _hash(subject, body),
        }
        for case_id, (subject, body, _split) in cases.items()
    ]
    payload = ("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n").encode()
    digest = hashlib.sha256(payload).hexdigest()
    (review / "blind_packet.jsonl").write_bytes(payload)
    splits = {"train": [], "validation": [], "test": []}
    for case_id, (_subject, _body, split) in cases.items():
        splits[split].append(case_id)
    (review / "triage_manifest.json").write_text(
        json.dumps({"packet_sha256": digest, "publisher_splits": splits}), encoding="utf-8"
    )
    (review / "hard_negative_plan.json").write_text(
        json.dumps(
            {
                "status": "HARD_NEGATIVE_TRAIN_REVIEW_PENDING",
                "packet_sha256": digest,
                "initial_train": 2,
                "human_evaluation_required": ["K000001", "K000002", "K000003"],
                "train_review_queue": ["K000004", "K000005"],
            }
        ),
        encoding="utf-8",
    )
    return review


def _fill(path: Path, changes: dict[str, dict[str, str]]) -> None:
    book = load_workbook(path)
    sheet = book["Pendientes"]
    for row in sheet.iter_rows(min_row=2):
        if row[0].value in changes:
            for column, value in changes[row[0].value].items():
                row[column].value = value
    book.save(path)


def test_export_and_import_round_trip(tmp_path):
    review = _study(tmp_path)
    workbook = tmp_path / "pending.xlsx"
    exported = export_workbook(review, workbook, reviewer="ADRIAN")
    assert exported["rows"] == 5
    assert exported["remaining_evaluation"] == 3

    sheet = load_workbook(workbook)["Pendientes"]
    assert [cell.value for cell in sheet[1]] == [
        "case_id",
        "cohorte",
        "particion",
        "asunto",
        "cuerpo",
        "content_sha256",
        "categoria",
        "subtipo_bec",
        "motivo",
    ]
    assert "source_label" not in {cell.value for cell in sheet[1]}

    _fill(
        workbook,
        {
            "K000001": {6: "BEC", 7: "BANK_ACCOUNT_CHANGE", 8: "Cambio de cuenta bancaria."},
            "K000002": {6: "Otro phishing", 8: "Pide credenciales personales."},
        },
    )
    dry = import_workbook(review, workbook, reviewer="ADRIAN")
    assert dry["imported"] == 2
    assert dry["pending_without_label"] == 3
    assert not (review / "single_annotations.jsonl").exists()

    written = import_workbook(review, workbook, reviewer="ADRIAN", write=True)
    assert written["written"] is True
    assert written["labels_total"] == {"BEC": 1, "OTHER_PHISHING": 1}
    lines = (review / "single_annotations.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2


def test_import_rejects_incomplete_or_changed_rows(tmp_path):
    review = _study(tmp_path)
    workbook = tmp_path / "pending.xlsx"
    export_workbook(review, workbook, reviewer="ADRIAN")

    _fill(workbook, {"K000001": {6: "BEC", 8: "Falta el subtipo."}})
    with pytest.raises(ValueError, match="subtipo"):
        import_workbook(review, workbook, reviewer="ADRIAN")

    _fill(workbook, {"K000001": {6: "OTHER_PHISHING", 8: "Credenciales."}})
    sheet = load_workbook(workbook)["Pendientes"]
    for row in sheet.iter_rows(min_row=2):
        if row[0].value == "K000002":
            row[4].value = "Texto alterado."
    book = sheet.parent
    book.save(workbook)
    with pytest.raises(ValueError, match="modificado"):
        import_workbook(review, workbook, reviewer="ADRIAN")
