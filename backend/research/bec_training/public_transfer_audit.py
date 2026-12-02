"""Ingesta y auditoría sin predicciones de LureBench frente a la cohorte v4."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import requests

from research.bec_training.external_benchmark import _sha
from research.bec_training.single_review import _exclusive, read_source

REVISION = "37e0756e52092eae500f5ccfe67d0b0da85118dc"
BASE_URL = f"https://huggingface.co/datasets/immu4989/lurebench-core/resolve/{REVISION}/"
SOURCE_SHA256 = {
    "train.jsonl": "3462cfb29fb2e7cc27915bfb549aad57289b43eea4568c09980899d4cea5352b",
    "test.jsonl": "359072204fccfac2f61973b0679027b315693cbb0ecdfd836d47e229e6aefba1",
}
V4_FROZEN_SHA256 = "c9466703914262c0844a7fac31e095ad1e456daa9ab79047f227bc19e4e49414"
V4_MODEL_SHA256 = "bb9e25e4504b3b6ecb91b26c6f6445f0432a9e914b7aba1f04c4f230865d9e94"
V4_REPORT_SHA256 = "8aca2de237a3cd768272f6fda13e620c2525883eef84b5a55bbe1dbb0f352eaf"
SHINGLE_WORDS = 5
NEAR_THRESHOLD = 0.8


def download(directory: Path) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for name, digest in SOURCE_SHA256.items():
        path = directory / name
        if not path.exists():
            response = requests.get(BASE_URL + name, timeout=180)
            response.raise_for_status()
            payload = response.content
            if (
                not payload
                or len(payload) > 65_000_000
                or hashlib.sha256(payload).hexdigest() != digest
            ):
                raise ValueError(f"LureBench {name} differs from pinned revision")
            _exclusive(path, payload)
        if _sha(path) != digest:
            raise ValueError(f"LureBench {name} changed on disk")
        sizes[name] = path.stat().st_size
    return {"revision": REVISION, "source_sha256": SOURCE_SHA256, "source_bytes": sizes}


def _norm(value: str) -> str:
    return " ".join(value.casefold().split())


def _fingerprint(value: str) -> str:
    return hashlib.sha256(_norm(value).encode("utf-8")).hexdigest()


def _shingles(value: str) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", value.casefold())
    return {
        tuple(words[index : index + SHINGLE_WORDS])
        for index in range(max(0, len(words) - SHINGLE_WORDS + 1))
    }


def _jaccard(left: set, right: set) -> float:
    if not left or not right:
        return 0.0
    if min(len(left), len(right)) / max(len(left), len(right)) < NEAR_THRESHOLD:
        return 0.0
    return len(left & right) / len(left | right)


def _near_groups(items: dict[str, str]) -> dict[str, str]:
    parent = {case_id: case_id for case_id in items}

    def root(case_id: str) -> str:
        while case_id != parent[case_id]:
            parent[case_id] = parent[parent[case_id]]
            case_id = parent[case_id]
        return case_id

    index: dict[tuple[str, ...], set[str]] = defaultdict(set)
    signatures = {}
    exact = {}
    for case_id, text in sorted(items.items()):
        value = _fingerprint(text)
        if value in exact:
            left, right = root(case_id), root(exact[value])
            parent[max(left, right)] = min(left, right)
        else:
            exact[value] = case_id
        signature = _shingles(text)
        candidates = set().union(*(index[key] for key in signature)) if signature else set()
        for other in candidates:
            if _jaccard(signature, signatures[other]) >= NEAR_THRESHOLD:
                left, right = root(case_id), root(other)
                parent[max(left, right)] = min(left, right)
        signatures[case_id] = signature
        for key in signature:
            index[key].add(case_id)
    return {case_id: root(case_id) for case_id in sorted(items)}


def _external_overlap(primary: dict[str, str], internal: dict[str, str]) -> dict:
    exact = defaultdict(set)
    index: dict[tuple[str, ...], set[str]] = defaultdict(set)
    signatures = {}
    for case_id, text in internal.items():
        exact[_fingerprint(text)].add(case_id)
        signature = _shingles(text)
        signatures[case_id] = signature
        for key in signature:
            index[key].add(case_id)
    matched_exact = set()
    matched_near = set()
    internal_near = set()
    for case_id, text in primary.items():
        if other_ids := exact.get(_fingerprint(text)):
            matched_exact.add(case_id)
            internal_near.update(other_ids)
        signature = _shingles(text)
        candidates = set().union(*(index[key] for key in signature)) if signature else set()
        for other in candidates:
            if _jaccard(signature, signatures[other]) >= NEAR_THRESHOLD:
                matched_near.add(case_id)
                internal_near.add(other)
    return {
        "external_exact": sorted(matched_exact),
        "external_near_including_exact": sorted(matched_exact | matched_near),
        "internal_near_cases": len(internal_near),
    }


def _load_lure(directory: Path) -> tuple[dict[str, dict], Counter]:
    rows = {}
    counts = Counter()
    for name, digest in SOURCE_SHA256.items():
        path = directory / name
        if _sha(path) != digest:
            raise ValueError(f"Pinned LureBench source changed: {name}")
        with path.open(encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                row = json.loads(line)
                case_id = row.get("id")
                if (
                    not isinstance(case_id, str)
                    or case_id in rows
                    or not isinstance(row.get("text"), str)
                    or not row["text"].strip()
                    or row.get("source") not in {"ai", "human"}
                    or row.get("typology")
                    not in {"bec", "phishing", "benign", "romance", "pig_butchering"}
                ):
                    raise ValueError(f"Invalid LureBench record in {name}:{number}")
                rows[case_id] = row
                counts[(name, row["source"], row["typology"])] += 1
    if len(rows) != 20388 or sum(counts.values()) != 20388:
        raise ValueError("LureBench cohort differs from the published v1.2 snapshot")
    expected = {
        ("train.jsonl", "ai", "bec"): 121,
        ("train.jsonl", "ai", "phishing"): 134,
        ("test.jsonl", "ai", "bec"): 23,
        ("test.jsonl", "ai", "phishing"): 15,
    }
    if any(counts[key] != value for key, value in expected.items()):
        raise ValueError("Matched AI email cells changed")
    return rows, counts


def _pinned_v4(source_csv: Path, review_dir: Path, model_dir: Path) -> dict[str, str]:
    frozen_path = review_dir / "frozen_manifest.json"
    model_path = model_dir / "model.joblib"
    report_path = model_dir / "training_report.json"
    if (
        _sha(frozen_path) != V4_FROZEN_SHA256
        or _sha(model_path) != V4_MODEL_SHA256
        or _sha(report_path) != V4_REPORT_SHA256
    ):
        raise ValueError("The frozen v4 model or study has changed")
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if (
        frozen.get("source_sha256") != _sha(source_csv)
        or frozen.get("packet_sha256") != _sha(review_dir / "blind_packet.jsonl")
        or frozen.get("cohort_version") != "v4_enriched"
        or report.get("frozen_manifest_sha256") != V4_FROZEN_SHA256
        or report.get("selected", {}).get("threshold") != 0.4
        or report.get("test_status") != "SEALED_NOT_EVALUATED"
    ):
        raise ValueError("Frozen v4 metadata differs from the source")
    selected_ids = set(frozen["groups"])
    selection = json.loads((review_dir / "selection_manifest.json").read_text(encoding="utf-8"))
    selected_ids.update(row["case_id"] for row in selection["selected"])
    source = read_source(source_csv)
    return {
        case_id: f"{source[case_id]['subject']}\n{source[case_id]['body']}"
        for case_id in sorted(selected_ids)
    }


def audit(directory: Path, source_csv: Path, review_dir: Path, model_dir: Path) -> dict:
    rows, counts = _load_lure(directory)
    primary = {
        case_id: row
        for case_id, row in rows.items()
        if row["source"] == "ai" and row["typology"] in {"bec", "phishing"}
    }
    if len(primary) != 293 or any(
        row.get("channel") != "email" or not row.get("generator") for row in primary.values()
    ):
        raise ValueError("AI BEC/phishing email cohort changed")
    primary_text = {case_id: row["text"] for case_id, row in primary.items()}
    groups = _near_groups(primary_text)
    group_sizes = Counter(groups.values())
    group_labels: dict[str, set[str]] = defaultdict(set)
    for case_id, group in groups.items():
        group_labels[group].add(primary[case_id]["typology"])
    v4_text = _pinned_v4(source_csv, review_dir, model_dir)
    overlap = _external_overlap(primary_text, v4_text)
    duplicate_counts = Counter(_fingerprint(row["text"]) for row in rows.values())
    report = {
        "status": "PUBLIC_TRANSFER_SOURCE_AUDITED_NOT_SCORED",
        "revision": REVISION,
        "source_sha256": SOURCE_SHA256,
        "v4_frozen_sha256": V4_FROZEN_SHA256,
        "v4_model_sha256": V4_MODEL_SHA256,
        "v4_training_report_sha256": V4_REPORT_SHA256,
        "audit_code_sha256": _sha(Path(__file__)),
        "n_records": len(rows),
        "n_primary": len(primary),
        "by_split_source_typology": {"|".join(key): count for key, count in sorted(counts.items())},
        "primary_by_generator_typology": {
            "|".join(key): value
            for key, value in sorted(
                Counter((row["generator"], row["typology"]) for row in primary.values()).items()
            )
        },
        "all_source_exact_duplicate_extra_rows": sum(n - 1 for n in duplicate_counts.values()),
        "primary_text_group_count": len(group_sizes),
        "primary_text_group_max_size": max(group_sizes.values()),
        "primary_text_mixed_typology_groups": sum(
            len(labels) > 1 for labels in group_labels.values()
        ),
        "primary_exact_duplicate_extra_rows": len(primary)
        - len({_fingerprint(text) for text in primary_text.values()}),
        "cross_v4_exact": len(overlap["external_exact"]),
        "cross_v4_near_including_exact": len(overlap["external_near_including_exact"]),
        "cross_v4_internal_near_cases": overlap["internal_near_cases"],
        "near_threshold": NEAR_THRESHOLD,
        "near_method": "casefold word-token 5-shingle Jaccard; transitive primary groups",
        "primary_members_sha256": hashlib.sha256(
            "\n".join(sorted(primary)).encode("utf-8")
        ).hexdigest(),
        "primary_overlap_source_ids": overlap["external_near_including_exact"],
        "test_status": "EXTERNAL_NOT_SCORED",
    }
    _exclusive(
        directory / "audit_manifest.json",
        (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode(),
    )
    return {key: report[key] for key in report if key not in {"primary_overlap_source_ids"}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("download", "audit"))
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--review-dir", type=Path)
    parser.add_argument("--model-dir", type=Path)
    args = parser.parse_args()
    if args.operation == "download":
        report = download(args.output_dir)
    else:
        if not args.csv or not args.review_dir or not args.model_dir:
            parser.error("audit requires --csv, --review-dir and --model-dir")
        report = audit(args.output_dir, args.csv, args.review_dir, args.model_dir)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
