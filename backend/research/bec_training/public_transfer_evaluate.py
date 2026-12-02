"""Plan sellado y evaluación externa única; nunca modifica el modelo v4."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from research.bec_training.external_benchmark import _sha
from research.bec_training.public_transfer_audit import (
    REVISION,
    SOURCE_SHA256,
    V4_FROZEN_SHA256,
    V4_MODEL_SHA256,
    V4_REPORT_SHA256,
    _fingerprint,
    _load_lure,
)
from research.bec_training.public_transfer_review import (
    HEADERS,
    REVIEWER,
    _packet_and_manifest,
)
from research.bec_training.review_workbook import LABEL_ALIASES, TYPE_ALIASES, _norm
from research.bec_training.single_review import Decision, _exclusive, load_decisions
from research.bec_training.triage_rules import suggest

PLAN_STATUS = "PUBLIC_TRANSFER_ANALYSIS_PINNED_NOT_SCORED"
FROZEN_STATUS = "PUBLIC_TRANSFER_HUMAN_LABELS_FROZEN_NOT_SCORED"
THRESHOLD = 0.4


def _repeat_packet(packet: list[dict], review: dict) -> tuple[list[dict], dict[str, str]]:
    by_id = {row["case_id"]: row for row in packet}
    ordered = sorted(
        review["repeat_case_ids"],
        key=lambda case_id: hashlib.sha256(f"PUBLIC_REPEAT_ORDER:{case_id}".encode()).hexdigest(),
    )
    if len(ordered) != 30 or len(set(ordered)) != 30 or not set(ordered) <= by_id.keys():
        raise ValueError("The fixed repeat cohort changed")
    pairs = [(f"K{index:06d}", source_id) for index, source_id in enumerate(ordered, 294)]
    return (
        [{**by_id[source_id], "case_id": repeat_id} for repeat_id, source_id in pairs],
        dict(pairs),
    )


def _payload(rows: list[dict]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")


def _mapping(directory: Path, packet: list[dict]) -> dict[str, dict]:
    values = [
        json.loads(line)
        for line in (directory / "private_mapping.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    mapping = {row["case_id"]: row for row in values}
    if (
        len(mapping) != len(packet)
        or set(mapping) != {row["case_id"] for row in packet}
        or any(mapping[row["case_id"]]["content_sha256"] != row["content_sha256"] for row in packet)
        or len({row["source_id"] for row in values}) != len(packet)
    ):
        raise ValueError("Private source mapping does not match the blind packet")
    return mapping


def pin(directory: Path, review_dir: Path, model_dir: Path) -> dict:
    packet, review = _packet_and_manifest(directory)
    mapping = _mapping(directory, packet)
    rows, _counts = _load_lure(directory)
    if any(
        mapping[case_id]["source_id"] not in rows
        or mapping[case_id]["publisher_typology"] != rows[mapping[case_id]["source_id"]]["typology"]
        or mapping[case_id]["generator"] != rows[mapping[case_id]["source_id"]]["generator"]
        or mapping[case_id]["content_sha256"]
        != _fingerprint(rows[mapping[case_id]["source_id"]]["text"])
        for case_id in mapping
    ):
        raise ValueError("Original typology/generator does not match the source")
    report_path = model_dir / "training_report.json"
    if (
        _sha(review_dir / "frozen_manifest.json") != V4_FROZEN_SHA256
        or _sha(model_dir / "model.joblib") != V4_MODEL_SHA256
        or _sha(report_path) != V4_REPORT_SHA256
    ):
        raise ValueError("Frozen v4 artifact differs from the external plan")
    training = json.loads(report_path.read_text(encoding="utf-8"))
    if (
        training.get("frozen_manifest_sha256") != V4_FROZEN_SHA256
        or training.get("selected", {}).get("threshold") != THRESHOLD
        or training.get("test_status") != "SEALED_NOT_EVALUATED"
    ):
        raise ValueError("Original v4 threshold or training report changed")
    repeat, _pairs = _repeat_packet(packet, review)
    plan = {
        "status": PLAN_STATUS,
        "revision": REVISION,
        "source_sha256": SOURCE_SHA256,
        "audit_manifest_sha256": _sha(directory / "audit_manifest.json"),
        "review_manifest_sha256": _sha(directory / "review_manifest.json"),
        "packet_sha256": review["packet_sha256"],
        "mapping_sha256": review["mapping_sha256"],
        "repeat_packet_sha256": hashlib.sha256(_payload(repeat)).hexdigest(),
        "v4_model_sha256": V4_MODEL_SHA256,
        "v4_frozen_sha256": V4_FROZEN_SHA256,
        "v4_training_report_sha256": V4_REPORT_SHA256,
        "scorer_code_sha256": _sha(Path(__file__)),
        "rule_code_sha256": _sha(Path(__file__).with_name("triage_rules.py")),
        "threshold": THRESHOLD,
        "adapter": "subject='', body=verbatim LureBench text; no Unicode/HTML rewriting",
        "primary": "all 293 ai bec/phishing email cases; report by generator",
        "secondary": "7378 human phishing and 12420 human benign: separate FPR by stratum",
        "human_labels": "BEC/OTHER_PHISHING/UNCERTAIN; exclude uncertain only in human-primary",
        "publisher_labels": "independent secondary audit of all 293 original typologies",
        "baseline": "triage-text-v2 POSIBLE_BEC=positive; other buckets=negative",
        "uncertainty": "descriptive only; 3 generator specifications, no family_id",
        "repeat_review": "30 fixed blinded repeats; original label retained; report self-agreement",
        "source_mix_precision": "NOT_ESTIMABLE_FOR_OPERATIONAL_PREVALENCE",
        "test_status": "EXTERNAL_NOT_SCORED",
    }
    _exclusive(
        directory / "analysis_plan.json",
        (json.dumps(plan, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return {"status": PLAN_STATUS, "primary": 293, "repeat": len(repeat), "threshold": THRESHOLD}


def _plan(directory: Path) -> tuple[list[dict], dict, dict]:
    packet, review = _packet_and_manifest(directory)
    path = directory / "analysis_plan.json"
    plan = json.loads(path.read_text(encoding="utf-8"))
    repeat, _pairs = _repeat_packet(packet, review)
    if (
        plan.get("status") != PLAN_STATUS
        or plan.get("revision") != REVISION
        or plan.get("source_sha256") != SOURCE_SHA256
        or plan.get("audit_manifest_sha256") != _sha(directory / "audit_manifest.json")
        or plan.get("review_manifest_sha256") != _sha(directory / "review_manifest.json")
        or plan.get("packet_sha256") != review["packet_sha256"]
        or plan.get("mapping_sha256") != review["mapping_sha256"]
        or plan.get("repeat_packet_sha256") != hashlib.sha256(_payload(repeat)).hexdigest()
        or plan.get("v4_model_sha256") != V4_MODEL_SHA256
        or plan.get("v4_frozen_sha256") != V4_FROZEN_SHA256
        or plan.get("v4_training_report_sha256") != V4_REPORT_SHA256
        or plan.get("scorer_code_sha256") != _sha(Path(__file__))
        or plan.get("rule_code_sha256") != _sha(Path(__file__).with_name("triage_rules.py"))
        or plan.get("threshold") != THRESHOLD
        or plan.get("test_status") != "EXTERNAL_NOT_SCORED"
    ):
        raise ValueError("Public-transfer analysis changed after pinning")
    return packet, review, plan


def _write_workbook(rows: list[dict], output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    book = Workbook()
    guide = book.active
    guide.title = "Instrucciones"
    guide["A1"] = "Control de consistencia: segunda revisión ciega, sin decisiones anteriores"
    guide["A2"] = "Rellena categoria, subtipo_bec si BEC y motivo. No cambies texto o hashes."
    guide.column_dimensions["A"].width = 115
    sheet = book.create_sheet("Pendientes")
    sheet.append(HEADERS)
    for row in rows:
        sheet.append([row["case_id"], row["body"], row["content_sha256"], "", "", ""])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="16324A")
    for column, width in {"A": 12, "B": 110, "C": 70, "D": 22, "E": 30, "F": 48}.items():
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
        sheet.row_dimensions[row[0].row].height = 72
    sheet.freeze_panes = "A2"
    book.save(output)


def repeat_export(directory: Path, output: Path) -> dict:
    packet, review, plan = _plan(directory)
    decisions = load_decisions(
        directory / "single_annotations.jsonl", packet_sha256=review["packet_sha256"]
    )
    if len(decisions) != 293 or set(decisions) != {row["case_id"] for row in packet}:
        raise ValueError("Complete the 293 original blinded labels before the repeat review")
    if (directory / "external_frozen_manifest.json").exists():
        raise ValueError("External labels are frozen")
    repeat, _pairs = _repeat_packet(packet, review)
    _write_workbook(repeat, output)
    return {
        "output": str(output),
        "repeat_cases": len(repeat),
        "plan_sha256": _sha(directory / "analysis_plan.json"),
        "test_status": plan["test_status"],
    }


def repeat_import(directory: Path, xlsx: Path, *, write: bool = False) -> dict:
    packet, review, plan = _plan(directory)
    if (directory / "external_frozen_manifest.json").exists():
        raise ValueError("External labels are frozen")
    repeat, _pairs = _repeat_packet(packet, review)
    by_id = {row["case_id"]: row for row in repeat}
    digest = plan["repeat_packet_sha256"]
    if (directory / "repeat_annotations.jsonl").exists():
        raise FileExistsError(directory / "repeat_annotations.jsonl")
    book = load_workbook(xlsx, data_only=True, read_only=True)
    if "Pendientes" not in book.sheetnames:
        raise ValueError("Repeat workbook has no Pendientes sheet")
    sheet = book["Pendientes"]
    if tuple(str(cell.value or "").strip() for cell in sheet[1][: len(HEADERS)]) != HEADERS:
        raise ValueError("Repeat workbook headers changed")
    decisions = {}
    for number, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), 2):
        if not any(value not in (None, "") for value in values):
            continue
        if len(values) < 6:
            raise ValueError(f"Repeat row {number} incomplete")
        case_id, body, fingerprint, label_raw, type_raw, reason_raw = values[:6]
        if case_id not in by_id or case_id in decisions:
            raise ValueError(f"Repeat row {number} unknown/duplicate")
        if body != by_id[case_id]["body"] or fingerprint != by_id[case_id]["content_sha256"]:
            raise ValueError(f"Repeat row {number} text or hash changed")
        label = LABEL_ALIASES.get(_norm(label_raw))
        bec_type = TYPE_ALIASES.get(_norm(type_raw)) if _norm(type_raw) else None
        reason = str(reason_raw or "").strip()
        if (
            label is None
            or (label == "BEC") != (bec_type is not None)
            or (label != "BEC" and _norm(type_raw))
            or not 4 <= len(reason) <= 500
        ):
            raise ValueError(f"Repeat row {number} label/type/reason invalid")
        decisions[case_id] = Decision(
            reviewer_id=REVIEWER,
            packet_sha256=digest,
            case_id=case_id,
            content_sha256=fingerprint,
            label=label,
            bec_type=bec_type,
            rationale=reason,
            reviewed_at=datetime.now(UTC),
        )
    if len(decisions) != 30:
        raise ValueError(f"Complete all 30 blind consistency labels ({len(decisions)}/30)")
    if write:
        _exclusive(
            directory / "repeat_annotations.jsonl",
            "".join(
                row.model_dump_json() + "\n"
                for row in sorted(decisions.values(), key=lambda item: item.case_id)
            ).encode(),
        )
    return {"valid": 30, "written": write, "test_status": "EXTERNAL_NOT_SCORED"}


def freeze(directory: Path) -> dict:
    packet, review, _plan_data = _plan(directory)
    primary = load_decisions(
        directory / "single_annotations.jsonl", packet_sha256=review["packet_sha256"]
    )
    if (
        set(primary) != {row["case_id"] for row in packet}
        or len(primary) != 293
        or any(primary[row["case_id"]].content_sha256 != row["content_sha256"] for row in packet)
    ):
        raise ValueError("Complete all 293 first-pass human decisions")
    repeat_packet, pairs = _repeat_packet(packet, review)
    repeats = load_decisions(
        directory / "repeat_annotations.jsonl",
        packet_sha256=hashlib.sha256(_payload(repeat_packet)).hexdigest(),
    )
    if set(repeats) != set(pairs) or any(
        repeats[case_id].content_sha256 != primary[original].content_sha256
        for case_id, original in pairs.items()
    ):
        raise ValueError("Complete all 30 pinned blind repeat decisions")
    if {row.reviewer_id for row in [*primary.values(), *repeats.values()]} != {REVIEWER}:
        raise ValueError("External annotations cannot mix reviewers")
    agreement = sum(
        repeats[case_id].label == primary[original].label for case_id, original in pairs.items()
    )
    report = {
        "status": FROZEN_STATUS,
        "revision": REVISION,
        "analysis_plan_sha256": _sha(directory / "analysis_plan.json"),
        "audit_manifest_sha256": _sha(directory / "audit_manifest.json"),
        "review_manifest_sha256": _sha(directory / "review_manifest.json"),
        "primary_annotations_sha256": _sha(directory / "single_annotations.jsonl"),
        "repeat_annotations_sha256": _sha(directory / "repeat_annotations.jsonl"),
        "scorer_code_sha256": _sha(Path(__file__)),
        "primary_counts": dict(Counter(row.label for row in primary.values())),
        "repeat_label_agreement": {"same": agreement, "total": 30},
        "uncertain_policy": "exclude only from human-primary; publisher audit retains all 293",
        "test_status": "EXTERNAL_NOT_SCORED",
    }
    _exclusive(
        directory / "external_frozen_manifest.json",
        (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return {
        "status": FROZEN_STATUS,
        "counts": report["primary_counts"],
        "agreement": report["repeat_label_agreement"],
    }


def _metrics(labels: list[str], predictions: list[int]) -> dict:
    if len(labels) != len(predictions):
        raise ValueError("Mismatched labels and predictions")
    tp = sum(label == "BEC" and pred for label, pred in zip(labels, predictions, strict=True))
    fn = sum(label == "BEC" and not pred for label, pred in zip(labels, predictions, strict=True))
    fp = sum(
        label == "OTHER_PHISHING" and pred for label, pred in zip(labels, predictions, strict=True)
    )
    tn = sum(
        label == "OTHER_PHISHING" and not pred
        for label, pred in zip(labels, predictions, strict=True)
    )
    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "recall": tp / (tp + fn) if tp + fn else None,
        "fpr": fp / (fp + tn) if fp + tn else None,
    }


def _score(model, texts: list[str]) -> list[int]:
    result = []
    for start in range(0, len(texts), 512):
        scores = model.predict_proba(texts[start : start + 512])[:, 1]
        result.extend(int(value >= THRESHOLD) for value in scores)
    return result


def evaluate(directory: Path, review_dir: Path, model_dir: Path, output: Path) -> dict:
    import joblib

    packet, review, _plan_data = _plan(directory)
    frozen_path = directory / "external_frozen_manifest.json"
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    if (
        frozen.get("status") != FROZEN_STATUS
        or frozen.get("test_status") != "EXTERNAL_NOT_SCORED"
        or frozen.get("scorer_code_sha256") != _sha(Path(__file__))
        or frozen.get("analysis_plan_sha256") != _sha(directory / "analysis_plan.json")
        or frozen.get("primary_annotations_sha256") != _sha(directory / "single_annotations.jsonl")
        or frozen.get("repeat_annotations_sha256") != _sha(directory / "repeat_annotations.jsonl")
        or _sha(review_dir / "frozen_manifest.json") != V4_FROZEN_SHA256
        or _sha(model_dir / "model.joblib") != V4_MODEL_SHA256
        or _sha(model_dir / "training_report.json") != V4_REPORT_SHA256
        or output.exists()
    ):
        raise ValueError("External score freeze or model does not match")
    decisions = load_decisions(
        directory / "single_annotations.jsonl", packet_sha256=review["packet_sha256"]
    )
    if set(decisions) != {row["case_id"] for row in packet}:
        raise ValueError("Human labels differ from the external freeze")
    mapping = _mapping(directory, packet)
    rows, _counts = _load_lure(directory)
    lock = directory / "external_score_lock.json"
    _exclusive(
        lock,
        (
            json.dumps({"frozen_sha256": _sha(frozen_path), "model_sha256": V4_MODEL_SHA256}) + "\n"
        ).encode(),
    )
    model = joblib.load(model_dir / "model.joblib")
    if list(model.classes_) != [0, 1]:
        raise ValueError("Unexpected model class order")
    texts = ["\n" + row["text"] for row in rows.values()]
    model_predictions = _score(model, texts)
    baseline_predictions = [
        int(suggest("", row["text"]).bucket == "POSIBLE_BEC") for row in rows.values()
    ]
    predicted = {
        case_id: (model_pred, rule_pred)
        for case_id, model_pred, rule_pred in zip(
            rows, model_predictions, baseline_predictions, strict=True
        )
    }
    primary = defaultdict(list)
    publisher = defaultdict(list)
    for case_id, item in decisions.items():
        origin = mapping[case_id]
        source_id = origin["source_id"]
        pair = predicted[source_id]
        publisher[origin["generator"]].append(
            ("BEC" if origin["publisher_typology"] == "bec" else "OTHER_PHISHING", pair)
        )
        if item.label != "UNCERTAIN":
            primary[origin["generator"]].append((item.label, pair))

    def summarize(group: list[tuple[str, tuple[int, int]]]) -> dict:
        labels = [label for label, _predictions in group]
        return {
            "n": len(labels),
            "model": _metrics(labels, [item[0] for _, item in group]),
            "fixed_text_rule": _metrics(labels, [item[1] for _, item in group]),
        }

    secondary = {}
    for typology in ("phishing", "benign"):
        selected = [
            predicted[case_id]
            for case_id, row in rows.items()
            if row["source"] == "human" and row["typology"] == typology
        ]
        secondary[typology] = {
            "n": len(selected),
            "model_fp": sum(pair[0] for pair in selected),
            "fixed_text_rule_fp": sum(pair[1] for pair in selected),
            "source_label": "published_human_origin_not_independently_adjudicated",
        }
    report = {
        "status": "PUBLIC_SYNTHETIC_TRANSFER_SINGLE_EXTERNAL_EVALUATION",
        "external_frozen_manifest_sha256": _sha(frozen_path),
        "v4_model_sha256": V4_MODEL_SHA256,
        "source_sha256": SOURCE_SHA256,
        "threshold": THRESHOLD,
        "reviewed_primary_by_generator": {
            key: summarize(value) for key, value in sorted(primary.items())
        },
        "reviewed_primary_total": summarize([item for value in primary.values() for item in value]),
        "original_publisher_labels_by_generator": {
            key: summarize(value) for key, value in sorted(publisher.items())
        },
        "human_origin_negative_strata": secondary,
        "excluded_uncertain_primary": sum(row.label == "UNCERTAIN" for row in decisions.values()),
        "repeat_label_agreement": frozen["repeat_label_agreement"],
        "family_independence": "NOT_ESTABLISHED_THREE_GENERATOR_SPECS",
        "operational_precision": "NOT_ESTIMABLE_FOR_CONSTRUCTED_SOURCE_MIX",
        "real_world_validity": "NOT_ESTABLISHED",
        "assist_eligible": False,
    }
    _exclusive(output, (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation", choices=("pin", "repeat-export", "repeat-import", "freeze", "evaluate")
    )
    parser.add_argument("--review-dir", required=True, type=Path)
    parser.add_argument("--xlsx", type=Path)
    parser.add_argument("--v4-review-dir", type=Path)
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    directory = args.review_dir
    if args.operation in {"pin", "evaluate"} and (not args.v4_review_dir or not args.model_dir):
        parser.error("pin/evaluate require --v4-review-dir and --model-dir")
    if args.operation in {"repeat-export", "repeat-import"} and not args.xlsx:
        parser.error("repeat-export/repeat-import require --xlsx")
    if args.operation == "pin":
        result = pin(directory, args.v4_review_dir, args.model_dir)
    elif args.operation == "repeat-export":
        result = repeat_export(directory, args.xlsx)
    elif args.operation == "repeat-import":
        result = repeat_import(directory, args.xlsx, write=args.write)
    elif args.operation == "freeze":
        result = freeze(directory)
    else:
        if not args.output:
            parser.error("evaluate requires --output")
        result = evaluate(directory, args.v4_review_dir, args.model_dir, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
