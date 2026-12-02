"""Intercambio Excel de la revisión ciega: exporta pendientes e importa etiquetas."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from app.schemas.dataset import ExpectedBECType
from research.bec_training.single_review import Decision, load_decisions, load_packet

HEADERS = (
    "case_id",
    "cohorte",
    "particion",
    "asunto",
    "cuerpo",
    "content_sha256",
    "categoria",
    "subtipo_bec",
    "motivo",
)
LABELS = ("BEC", "OTHER_PHISHING", "UNCERTAIN")
TYPE_VALUES = tuple(item.value for item in ExpectedBECType)
INK = "16324A"
YELLOW = "FFF4CC"
PALE = "EAF4F5"

LABEL_ALIASES = {
    "BEC": "BEC",
    "FRAUDE EMPRESARIAL": "BEC",
    "BEC - FRAUDE EMPRESARIAL": "BEC",
    "OTHER_PHISHING": "OTHER_PHISHING",
    "OTRO PHISHING": "OTHER_PHISHING",
    "OTRO PHISHING (NO BEC)": "OTHER_PHISHING",
    "UNCERTAIN": "UNCERTAIN",
    "INDETERMINADO": "UNCERTAIN",
    "NO SE PUEDE DETERMINAR": "UNCERTAIN",
}
TYPE_ALIASES = {
    "EXECUTIVE_IMPERSONATION": "EXECUTIVE_IMPERSONATION",
    "SUPLANTACION DE DIRECTIVO": "EXECUTIVE_IMPERSONATION",
    "VENDOR_FRAUD": "VENDOR_FRAUD",
    "FRAUDE DE PROVEEDOR": "VENDOR_FRAUD",
    "BANK_ACCOUNT_CHANGE": "BANK_ACCOUNT_CHANGE",
    "CAMBIO DE CUENTA BANCARIA": "BANK_ACCOUNT_CHANGE",
    "SENSITIVE_DATA_REQUEST": "SENSITIVE_DATA_REQUEST",
    "SOLICITUD DE DATOS SENSIBLES": "SENSITIVE_DATA_REQUEST",
    "OTHER": "OTHER",
    "OTRO": "OTHER",
    "OTRO TIPO BEC": "OTHER",
}


def _norm(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.upper().split())


def _sha_text(subject: str, body: str) -> str:
    key = " ".join(f"{subject}\n{body}".casefold().split())
    return hashlib.sha256(key.encode()).hexdigest()


def _load_study(review_dir: Path) -> tuple[dict, str, dict, dict]:
    packet, digest = load_packet(review_dir / "blind_packet.jsonl")
    plan = json.loads((review_dir / "hard_negative_plan.json").read_text(encoding="utf-8"))
    triage = json.loads((review_dir / "triage_manifest.json").read_text(encoding="utf-8"))
    if plan.get("status") != "HARD_NEGATIVE_TRAIN_REVIEW_PENDING":
        raise ValueError("El plan de revisión no está en estado pendiente")
    if plan.get("packet_sha256") != digest or triage.get("packet_sha256") != digest:
        raise ValueError("Los manifiestos no corresponden al paquete ciego")
    return {row["case_id"]: row for row in packet}, digest, plan, triage


def _pending_rows(
    rows: dict[str, dict], plan: dict, triage: dict, digest: str, reviewer: str, done: set[str]
) -> tuple[list[dict], int, int]:
    split_of = {
        case_id: split for split, ids in triage["publisher_splits"].items() for case_id in ids
    }
    evaluation = plan["human_evaluation_required"]
    train = plan["train_review_queue"][: plan["initial_train"]]
    eval_order = [
        case_id
        for case_id in random.Random(f"{digest}:{reviewer}").sample(evaluation, len(evaluation))
        if case_id not in done
    ]
    train_order = [
        case_id
        for case_id in random.Random(f"{digest}:{reviewer}:train").sample(train, len(train))
        if case_id not in done
    ]
    output = []
    for cohort, ids in (("Evaluación", eval_order), ("Entrenamiento", train_order)):
        for case_id in ids:
            row = rows[case_id]
            output.append(
                {
                    "case_id": case_id,
                    "cohorte": cohort,
                    "particion": split_of[case_id],
                    "asunto": row["subject"],
                    "cuerpo": row["body"],
                    "content_sha256": row["content_sha256"],
                }
            )
    return (
        output,
        len(evaluation) - sum(case_id in done for case_id in evaluation),
        (len(train) - sum(case_id in done for case_id in train)),
    )


def _style_header(sheet, columns: int) -> None:
    for cell in sheet[1][:columns]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=INK)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    sheet.freeze_panes = "A2"
    sheet.row_dimensions[1].height = 30


def export_workbook(review_dir: Path, output: Path, *, reviewer: str = "ADRIAN") -> dict:
    rows, digest, plan, triage = _load_study(review_dir)
    decisions = load_decisions(review_dir / "single_annotations.jsonl", packet_sha256=digest)
    pending, remaining_eval, remaining_train = _pending_rows(
        rows, plan, triage, digest, reviewer, set(decisions)
    )
    book = Workbook()
    guide = book.active
    guide.title = "Instrucciones"
    guide.column_dimensions["A"].width = 120
    guide["A1"] = "Revisión BEC: casos pendientes"
    guide["A1"].font = Font(bold=True, size=16, color=INK)
    lines = [
        "",
        "Este archivo contiene los casos que aún no tienen decisión humana registrada.",
        "No muestra etiqueta del publicador, predicciones, borradores ni franja de triaje.",
        "",
        f"Pendientes de evaluación: {remaining_eval}",
        f"Pendientes de entrenamiento: {remaining_train}",
        f"Total de filas en este archivo: {len(pending)}",
        "",
        "Cómo completarlo",
        "1. Rellena solo la columna categoria de las filas que revises.",
        "2. Si eliges BEC, completa subtipo_bec. En cualquier otra categoría, déjalo vacío.",
        "3. Escribe un motivo breve en motivo (mínimo 4 caracteres).",
        "4. Deja vacía la categoría si no revisaste la fila; no la borres.",
        "5. No edites case_id, asunto, cuerpo ni content_sha256: identifican el texto original.",
        "",
        "Valores permitidos",
        "categoria: BEC, OTHER_PHISHING, UNCERTAIN",
        "subtipo_bec: " + ", ".join(TYPE_VALUES),
        "",
        "Criterio",
        "BEC: suplanta autoridad, proveedor o cuenta de trabajo para pedir pago, cambio de cuenta,",
        "datos sensibles o una acción de negocio. La urgencia o un enlace no bastan.",
        "OTHER_PHISHING: phishing sin esa mecánica empresarial (credenciales, cuentas personales,",
        "entregas, impuestos, estafas genéricas).",
        "UNCERTAIN: el texto no permite decidir; se excluye del análisis primario.",
        "",
        "Al terminar, devuelve este mismo archivo sin cambiar hojas ni encabezados.",
    ]
    for offset, text in enumerate(lines, start=2):
        guide[f"A{offset}"] = text
        guide[f"A{offset}"].alignment = Alignment(wrap_text=True, vertical="top")

    sheet = book.create_sheet("Pendientes")
    sheet.append(HEADERS)
    for row in pending:
        sheet.append([row.get(header, "") for header in HEADERS])
    _style_header(sheet, len(HEADERS))
    for column, width in {
        "A": 11,
        "B": 15,
        "C": 12,
        "D": 38,
        "E": 105,
        "F": 68,
        "G": 18,
        "H": 26,
        "I": 46,
    }.items():
        sheet.column_dimensions[column].width = width
    last = max(sheet.max_row, 2)
    for row in sheet.iter_rows(min_row=2, max_row=last):
        row[3].alignment = Alignment(wrap_text=True, vertical="top")
        row[4].alignment = Alignment(wrap_text=True, vertical="top")
        row[8].alignment = Alignment(wrap_text=True, vertical="top")
        for index in (6, 7, 8):
            row[index].fill = PatternFill("solid", fgColor=YELLOW)
    for row_number in range(2, last + 1):
        sheet.row_dimensions[row_number].height = 60
    labels = DataValidation(
        type="list", formula1='"' + ",".join(LABELS) + '"', allow_blank=True, showDropDown=False
    )
    types = DataValidation(
        type="list",
        formula1='"' + ",".join(TYPE_VALUES) + '"',
        allow_blank=True,
        showDropDown=False,
    )
    sheet.add_data_validation(labels)
    sheet.add_data_validation(types)
    labels.add(f"G2:G{last}")
    types.add(f"H2:H{last}")

    output.parent.mkdir(parents=True, exist_ok=True)
    book.save(output)
    return {
        "output": str(output),
        "rows": len(pending),
        "remaining_evaluation": remaining_eval,
        "remaining_train": remaining_train,
        "already_reviewed": len(decisions),
    }


def _read_rows(path: Path) -> list[tuple[int, dict]]:
    book = load_workbook(path, data_only=True)
    if "Pendientes" not in book.sheetnames:
        raise ValueError("Falta la hoja Pendientes")
    sheet = book["Pendientes"]
    header = tuple(str(cell.value or "").strip() for cell in sheet[1][: len(HEADERS)])
    if header != HEADERS:
        raise ValueError(f"Encabezados inesperados: {header}")
    output = []
    for number, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        if not any(value not in (None, "") for value in values[: len(HEADERS)]):
            continue
        output.append((number, dict(zip(HEADERS, values, strict=True))))
    return output


def import_workbook(
    review_dir: Path,
    xlsx: Path,
    *,
    reviewer: str = "ADRIAN",
    write: bool = False,
    replace: bool = False,
) -> dict:
    rows, digest, plan, triage = _load_study(review_dir)
    split_of = {
        case_id: split for split, ids in triage["publisher_splits"].items() for case_id in ids
    }
    evaluation = set(plan["human_evaluation_required"])
    train = set(plan["train_review_queue"][: plan["initial_train"]])
    existing = load_decisions(review_dir / "single_annotations.jsonl", packet_sha256=digest)
    if existing and next(iter(existing.values())).reviewer_id != reviewer:
        raise ValueError("No se puede mezclar otro revisor en este archivo")

    errors: list[str] = []
    imported: dict[str, Decision] = {}
    pending = 0
    conflicts: list[str] = []
    seen: set[str] = set()
    for number, row in _read_rows(xlsx):
        case_id = str(row["case_id"] or "").strip()
        label_raw = _norm(row["categoria"])
        if not case_id and not label_raw:
            continue
        if case_id not in rows:
            errors.append(f"fila {number}: case_id desconocido {case_id!r}")
            continue
        if case_id in seen:
            errors.append(f"fila {number}: case_id duplicado {case_id}")
            continue
        seen.add(case_id)
        case = rows[case_id]
        if str(row["asunto"] or "") != case["subject"] or str(row["cuerpo"] or "") != case["body"]:
            errors.append(f"fila {number}: el texto de {case_id} fue modificado")
            continue
        if str(row["content_sha256"] or "").strip() != case["content_sha256"]:
            errors.append(f"fila {number}: hash de contenido alterado en {case_id}")
            continue
        cohort = _norm(row["cohorte"])
        expected_split = split_of.get(case_id)
        if case_id in evaluation:
            expected_cohort = "EVALUACION"
        elif case_id in train:
            expected_cohort = "ENTRENAMIENTO"
        else:
            errors.append(f"fila {number}: {case_id} no pertenece a la muestra exportada")
            continue
        if cohort != expected_cohort:
            errors.append(f"fila {number}: cohorte inesperada para {case_id}")
            continue
        if _norm(row["particion"]) != _norm(expected_split):
            errors.append(f"fila {number}: partición inesperada para {case_id}")
            continue
        if not label_raw:
            pending += 1
            continue
        label = LABEL_ALIASES.get(label_raw)
        if label is None:
            errors.append(f"fila {number}: categoría no válida {row['categoria']!r}")
            continue
        type_raw = _norm(row["subtipo_bec"])
        bec_type = TYPE_ALIASES.get(type_raw) if type_raw else None
        if label == "BEC" and bec_type is None:
            errors.append(f"fila {number}: BEC requiere subtipo_bec válido")
            continue
        if label != "BEC" and type_raw:
            errors.append(f"fila {number}: solo BEC admite subtipo_bec")
            continue
        rationale = str(row["motivo"] or "").strip()
        if len(rationale) < 4:
            errors.append(f"fila {number}: motivo demasiado corto en {case_id}")
            continue
        if len(rationale) > 500:
            errors.append(f"fila {number}: motivo supera 500 caracteres en {case_id}")
            continue
        if case_id in existing and not replace:
            conflicts.append(case_id)
            continue
        try:
            imported[case_id] = Decision(
                reviewer_id=reviewer,
                packet_sha256=digest,
                case_id=case_id,
                content_sha256=case["content_sha256"],
                label=label,
                bec_type=bec_type,
                rationale=rationale,
                reviewed_at=datetime.now(UTC),
            )
        except ValueError as error:
            errors.append(f"fila {number}: {error}")
    if errors:
        raise ValueError("Errores de validación:\n" + "\n".join(errors[:25]))

    merged = dict(existing)
    merged.update(imported)
    counts: dict[str, int] = {}
    for decision in merged.values():
        counts[decision.label] = counts.get(decision.label, 0) + 1
    summary = {
        "rows_in_file": len(seen),
        "imported": len(imported),
        "pending_without_label": pending,
        "skipped_existing": len(conflicts),
        "skipped_existing_ids": conflicts[:10],
        "written": bool(write and imported),
        "annotations_total": len(merged),
        "labels_total": counts,
        "remaining_evaluation": len(evaluation - set(merged)),
        "remaining_train": len(train - set(merged)),
    }
    if not write or not imported:
        return summary
    if (review_dir / "frozen_manifest.json").exists():
        raise ValueError("La revisión está congelada y no admite cambios")
    contents = "".join(
        decision.model_dump_json() + "\n"
        for decision in sorted(merged.values(), key=lambda item: item.case_id)
    )
    temporary = review_dir / "single_annotations.tmp"
    temporary.write_text(contents, encoding="utf-8", newline="\n")
    os.replace(temporary, review_dir / "single_annotations.jsonl")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("export", "import"))
    parser.add_argument("--review-dir", required=True, type=Path)
    parser.add_argument("--xlsx", required=True, type=Path)
    parser.add_argument("--reviewer", default="ADRIAN")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    if args.operation == "export":
        result = export_workbook(args.review_dir, args.xlsx, reviewer=args.reviewer)
    else:
        result = import_workbook(
            args.review_dir,
            args.xlsx,
            reviewer=args.reviewer,
            write=args.write,
            replace=args.replace,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
