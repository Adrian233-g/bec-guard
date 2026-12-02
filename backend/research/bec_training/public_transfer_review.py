"""Paquete ciego y revisión Excel para 293 casos IA de transferencia pública."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from research.bec_training.external_benchmark import _sha
from research.bec_training.public_transfer_audit import (
    REVISION,
    SOURCE_SHA256,
    V4_FROZEN_SHA256,
    V4_MODEL_SHA256,
    _fingerprint,
    _load_lure,
)
from research.bec_training.review_workbook import LABEL_ALIASES, TYPE_ALIASES, TYPE_VALUES, _norm
from research.bec_training.single_review import (
    Decision,
    _exclusive,
    load_decisions,
    load_packet,
)

STATUS = "PUBLIC_TRANSFER_BLIND_REVIEW_PENDING"
HEADERS = ("case_id", "texto", "content_sha256", "categoria", "subtipo_bec", "motivo")
REVIEWER = "ADRIAN"
REPEAT_SEED = "PUBLIC_TRANSFER_REPEAT_20261130"


def _load_audit(directory: Path) -> dict:
    from research.bec_training import public_transfer_audit

    audit_path = directory / "audit_manifest.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if (
        audit.get("status") != "PUBLIC_TRANSFER_SOURCE_AUDITED_NOT_SCORED"
        or audit.get("revision") != REVISION
        or audit.get("source_sha256") != SOURCE_SHA256
        or audit.get("v4_frozen_sha256") != V4_FROZEN_SHA256
        or audit.get("v4_model_sha256") != V4_MODEL_SHA256
        or audit.get("audit_code_sha256") != _sha(Path(public_transfer_audit.__file__))
        or audit.get("n_primary") != 293
        or audit.get("cross_v4_near_including_exact") != 0
        or audit.get("primary_text_mixed_typology_groups") != 0
    ):
        raise ValueError("Source audit is not suitable for a blind external cohort")
    return audit


def _repeat_ids(mapping: list[dict]) -> list[str]:
    selected = []
    for typology in ("bec", "phishing"):
        pool = [row for row in mapping if row["publisher_typology"] == typology]
        ordered = sorted(
            pool,
            key=lambda row: hashlib.sha256(
                f"{REPEAT_SEED}:{row['source_id']}".encode()
            ).hexdigest(),
        )
        if len(pool) < 15:
            raise ValueError("Too few candidates for a fixed blind consistency sample")
        selected.extend(row["case_id"] for row in ordered[:15])
    return sorted(selected)


def prepare(directory: Path) -> dict:
    audit = _load_audit(directory)
    rows, _counts = _load_lure(directory)
    primary = [
        row
        for row in rows.values()
        if row["source"] == "ai" and row["typology"] in {"bec", "phishing"}
    ]
    ordered = sorted(
        primary,
        key=lambda row: hashlib.sha256(f"PUBLIC_TRANSFER_V1:{row['id']}".encode()).hexdigest(),
    )
    if (
        len(ordered) != 293
        or hashlib.sha256("\n".join(sorted(row["id"] for row in ordered)).encode()).hexdigest()
        != audit["primary_members_sha256"]
    ):
        raise ValueError("The audited candidate list has changed")
    packet = []
    mapping = []
    for index, row in enumerate(ordered, 1):
        case_id = f"K{index:06d}"
        digest = _fingerprint(row["text"])
        packet.append(
            {
                "case_id": case_id,
                "subject": "",
                "body": row["text"],
                "content_sha256": digest,
            }
        )
        mapping.append(
            {
                "case_id": case_id,
                "source_id": row["id"],
                "publisher_typology": row["typology"],
                "generator": row["generator"],
                "content_sha256": digest,
            }
        )
    packet_bytes = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in packet).encode()
    mapping_bytes = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in mapping).encode()
    repeats = _repeat_ids(mapping)
    manifest = {
        "status": STATUS,
        "revision": REVISION,
        "audit_manifest_sha256": _sha(directory / "audit_manifest.json"),
        "packet_sha256": hashlib.sha256(packet_bytes).hexdigest(),
        "mapping_sha256": hashlib.sha256(mapping_bytes).hexdigest(),
        "v4_frozen_sha256": V4_FROZEN_SHA256,
        "v4_model_sha256": V4_MODEL_SHA256,
        "review_code_sha256": _sha(Path(__file__)),
        "reviewer_id": REVIEWER,
        "n_primary": len(packet),
        "n_repeat": len(repeats),
        "repeat_case_ids": repeats,
        "repeat_seed": REPEAT_SEED,
        "adapter": "LureBench text -> subject='', body=text; unchanged Unicode/HTML",
        "test_status": "EXTERNAL_NOT_SCORED",
    }
    _exclusive(directory / "blind_packet.jsonl", packet_bytes)
    _exclusive(directory / "private_mapping.jsonl", mapping_bytes)
    _exclusive(
        directory / "review_manifest.json",
        (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return {
        "status": STATUS,
        "packet_sha256": manifest["packet_sha256"],
        "n_primary": len(packet),
        "n_repeat_planned": len(repeats),
    }


def _packet_and_manifest(directory: Path) -> tuple[list[dict], dict]:
    _load_audit(directory)
    packet, digest = load_packet(directory / "blind_packet.jsonl")
    manifest = json.loads((directory / "review_manifest.json").read_text(encoding="utf-8"))
    if (
        manifest.get("status") != STATUS
        or manifest.get("revision") != REVISION
        or manifest.get("n_primary") != 293
        or manifest.get("packet_sha256") != digest
        or manifest.get("mapping_sha256") != _sha(directory / "private_mapping.jsonl")
        or manifest.get("audit_manifest_sha256") != _sha(directory / "audit_manifest.json")
        or manifest.get("review_code_sha256") != _sha(Path(__file__))
        or manifest.get("test_status") != "EXTERNAL_NOT_SCORED"
        or len(packet) != 293
    ):
        raise ValueError("Blind review provenance changed")
    return packet, manifest


def export_workbook(directory: Path, output: Path) -> dict:
    packet, manifest = _packet_and_manifest(directory)
    decisions = load_decisions(
        directory / "single_annotations.jsonl", packet_sha256=manifest["packet_sha256"]
    )
    book = Workbook()
    guide = book.active
    guide.title = "Instrucciones"
    instructions = (
        "Revisión externa ciega: BEC frente a otro phishing",
        "Sin etiqueta publicada, generador, split, borradores ni predicciones.",
        "BEC: suplantación de autoridad, proveedor o cuenta de trabajo para un fraude empresarial.",
        "OTHER_PHISHING: phishing sin esa mecánica empresarial. UNCERTAIN: evidencia insuficiente.",
        "Si BEC, elegir subtipo. En todo caso revisado escribir motivo de al menos 4 caracteres.",
        "Dejar categoria vacía para filas no revisadas; no cambiar case_id, texto ni hash.",
        "La anotación no abre el test ni habilita el modelo en producción.",
    )
    for index, line in enumerate(instructions, 1):
        guide.cell(index, 1, line)
    guide.column_dimensions["A"].width = 125
    sheet = book.create_sheet("Pendientes")
    sheet.append(HEADERS)
    for row in packet:
        if row["case_id"] not in decisions:
            sheet.append([row["case_id"], row["body"], row["content_sha256"], "", "", ""])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="16324A")
    for column, width in {"A": 12, "B": 110, "C": 70, "D": 22, "E": 30, "F": 48}.items():
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"
    for row in sheet.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
        row[5].alignment = Alignment(wrap_text=True, vertical="top")
        for index in (3, 4, 5):
            row[index].fill = PatternFill("solid", fgColor="FFF4CC")
        sheet.row_dimensions[row[0].row].height = 72
    last = max(sheet.max_row, 2)
    labels = DataValidation(
        type="list", formula1='"BEC,OTHER_PHISHING,UNCERTAIN"', allow_blank=True
    )
    types = DataValidation(
        type="list", formula1='"' + ",".join(TYPE_VALUES) + '"', allow_blank=True
    )
    sheet.add_data_validation(labels)
    sheet.add_data_validation(types)
    labels.add(f"D2:D{last}")
    types.add(f"E2:E{last}")
    if output.exists():
        raise FileExistsError(output)
    book.save(output)
    return {"output": str(output), "pending": len(packet) - len(decisions)}


def import_workbook(directory: Path, xlsx: Path, *, write: bool = False) -> dict:
    packet, manifest = _packet_and_manifest(directory)
    by_id = {row["case_id"]: row for row in packet}
    digest = manifest["packet_sha256"]
    existing = load_decisions(directory / "single_annotations.jsonl", packet_sha256=digest)
    book = load_workbook(xlsx, data_only=True, read_only=True)
    if "Pendientes" not in book.sheetnames:
        raise ValueError("Falta la hoja Pendientes")
    sheet = book["Pendientes"]
    header = tuple(str(cell.value or "").strip() for cell in sheet[1][: len(HEADERS)])
    if header != HEADERS:
        raise ValueError("Los encabezados de revisión no corresponden a la cohorte")
    imported = {}
    seen = set()
    pending = 0
    for number, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), 2):
        if not any(value not in (None, "") for value in values):
            continue
        if len(values) < len(HEADERS):
            raise ValueError(f"Fila {number} incompleta")
        case_id, body, content_sha, label_raw, type_raw, rationale_raw = values[:6]
        if case_id not in by_id or case_id in seen or case_id in existing:
            raise ValueError(f"Fila {number}: case_id inválido, duplicado o ya revisado")
        seen.add(case_id)
        if body != by_id[case_id]["body"] or content_sha != by_id[case_id]["content_sha256"]:
            raise ValueError(f"Fila {number}: texto o huella alterados")
        if not _norm(label_raw):
            if _norm(type_raw) or str(rationale_raw or "").strip():
                raise ValueError(f"Fila {number}: subtipo o motivo sin categoría")
            pending += 1
            continue
        label = LABEL_ALIASES.get(_norm(label_raw))
        bec_type = TYPE_ALIASES.get(_norm(type_raw)) if _norm(type_raw) else None
        rationale = str(rationale_raw or "").strip()
        if (
            label is None
            or (label == "BEC") != (bec_type is not None)
            or (label != "BEC" and _norm(type_raw))
            or not 4 <= len(rationale) <= 500
        ):
            raise ValueError(f"Fila {number}: etiqueta, subtipo o motivo inválido")
        imported[case_id] = Decision(
            reviewer_id=REVIEWER,
            packet_sha256=digest,
            case_id=case_id,
            content_sha256=content_sha,
            label=label,
            bec_type=bec_type,
            rationale=rationale,
            reviewed_at=datetime.now(UTC),
        )
    if not seen or seen | set(existing) != set(by_id):
        raise ValueError("El archivo no contiene todas las filas ciegas de la cohorte")
    merged = dict(existing)
    merged.update(imported)
    summary = {
        "rows_in_file": len(seen),
        "new_decisions": len(imported),
        "pending_without_label": pending,
        "total_decisions": len(merged),
        "labels": dict(Counter(row.label for row in merged.values())),
        "written": bool(write and imported),
        "external_test_status": "NOT_SCORED",
    }
    if write and imported:
        if (directory / "external_frozen_manifest.json").exists():
            raise ValueError("Las decisiones externas ya están congeladas")
        path = directory / "single_annotations.jsonl"
        contents = "".join(
            row.model_dump_json() + "\n"
            for row in sorted(merged.values(), key=lambda item: item.case_id)
        )
        temporary = directory / "single_annotations.tmp"
        temporary.write_text(contents, encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "export", "import"))
    parser.add_argument("--review-dir", required=True, type=Path)
    parser.add_argument("--xlsx", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.operation == "prepare":
        result = prepare(args.review_dir)
    else:
        if args.xlsx is None:
            parser.error("export/import require --xlsx")
        result = (
            export_workbook(args.review_dir, args.xlsx)
            if args.operation == "export"
            else import_workbook(args.review_dir, args.xlsx, write=args.write)
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
