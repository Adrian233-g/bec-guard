"""Revisión ciega rápida de UN evaluador para categorizar phishing sintético como BEC."""

import hashlib
import json
import os
import random
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, cast

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.dataset import ExpectedBECType  # noqa: E402
from research.bec_training.hard_negative_review import (  # noqa: E402
    EXTRA_BATCH,
    INITIAL_TRAIN,
    train_queue,
)
from research.bec_training.single_review import (  # noqa: E402
    Decision,
    load_decisions,
    load_packet,
    save_decision,
)

st.set_page_config(
    page_title="Revisión rápida · BEC",
    page_icon=":material/rule:",
    layout="centered",
)
for name in (
    "packet",
    "packet_sha",
    "order",
    "directory",
    "reviewer",
    "triage",
    "triage_hash",
    "weak",
    "weak_hash",
    "hard_plan",
    "hard_hash",
    "active_case_id",
    "train_visible_count",
    "correct_case",
):
    if name not in st.session_state:
        st.session_state[name] = None

default_dir = os.environ.get(
    "BEC_SINGLE_REVIEW_DIR",
    str(Path(__file__).resolve().parents[2] / "artifacts" / "research" / "bec_single_v3"),
)

with (
    st.sidebar,
    st.expander("Fundamento científico y oficial de la rúbrica", icon=":material/school:"),
):
    st.markdown(
        "**BEC:** suplanta autoridad, proveedor o cuenta de trabajo para pedir pagos, "
        "cambio de cuenta, datos sensibles o una acción de negocio. La urgencia sola no basta.\n\n"
        "**Otro phishing:** credenciales, redes sociales, impuestos o estafas sin contexto "
        "empresarial BEC.\n\n"
        "**No se puede determinar:** el texto no permite distinguirlo; se excluye.\n\n"
        "Fuentes: FBI/IC3 (2023, 2024), Cidon et al. y Ho et al. (USENIX 2019), CISA, "
        "Ratner et al. (PVLDB 2017). Matriz completa en "
        "`docs/research/FUNDAMENTO_RUBRICA_BEC.md`.\n\n"
        "**Ayuda inglés → español:** wire transfer = transferencia · invoice = factura · "
        "CEO/CFO = director general/financiero · verify your identity = verifica tu identidad "
        "(esto solo NO implica BEC). En Edge/Chrome: clic derecho → «Traducir al español»."
    )

with st.sidebar, st.expander("Paquete local", icon=":material/folder:"):
    chosen = st.text_input("Directorio local del paquete", value=default_dir, key="review_dir")
    st.caption("Evaluador fijo: ADRIAN. Todo se guarda solo en esta máquina.")
    load_clicked = st.button("Recargar paquete", key="load_packet", width="stretch")
reviewer = "ADRIAN"


def open_packet() -> None:
    directory = Path(chosen)
    manifest = json.loads((directory / "selection_manifest.json").read_text(encoding="utf-8"))
    cases, digest = load_packet(directory / "blind_packet.jsonl")
    if (
        manifest.get("status") != "SINGLE_ANNOTATOR_SYNTHETIC_PENDING"
        or manifest.get("packet_sha256") != digest
    ):
        raise ValueError("Selection and review packet do not match")
    triage_path = directory / "triage_manifest.json"
    triage = None
    triage_hash = None
    if triage_path.is_file():
        triage_bytes = triage_path.read_bytes()
        triage = json.loads(triage_bytes)
        triage_hash = hashlib.sha256(triage_bytes).hexdigest()
        if (
            triage.get("status") != "TRIAGE_REVIEW_PENDING"
            or triage.get("packet_sha256") != digest
            or not set(triage.get("review_required", [])) <= {row["case_id"] for row in cases}
        ):
            raise ValueError("Triage review list differs from the blind packet")
    weak_path = directory / "weak_train_manifest.json"
    weak = None
    weak_hash = None
    if weak_path.is_file():
        if triage is None:
            raise ValueError("Weak-training cohort needs its triage allocation")
        weak_bytes = weak_path.read_bytes()
        weak = json.loads(weak_bytes)
        weak_hash = hashlib.sha256(weak_bytes).hexdigest()
        evaluation = set(
            triage["publisher_splits"]["validation"] + triage["publisher_splits"]["test"]
        )
        if (
            weak.get("status") != "WEAK_TRAIN_HUMAN_EVAL_PENDING"
            or weak.get("packet_sha256") != digest
            or weak.get("triage_manifest_sha256") != triage_hash
            or not set(weak.get("review_required", [])) <= evaluation
        ):
            raise ValueError("Weak-training review list differs from the sealed evaluation")
    hard_path = directory / "hard_negative_plan.json"
    hard_plan = None
    hard_hash = None
    if hard_path.is_file():
        if triage is None or weak is None:
            raise ValueError("Hard-negative review needs its original allocation")
        hard_bytes = hard_path.read_bytes()
        hard_plan = json.loads(hard_bytes)
        hard_hash = hashlib.sha256(hard_bytes).hexdigest()
        if (
            hard_plan.get("status") != "HARD_NEGATIVE_TRAIN_REVIEW_PENDING"
            or hard_plan.get("packet_sha256") != digest
            or hard_plan.get("triage_manifest_sha256") != triage_hash
            or hard_plan.get("weak_train_manifest_sha256") != weak_hash
            or hard_plan.get("train_review_queue") != train_queue(triage, weak)
            or hard_plan.get("human_evaluation_required") != weak["review_required"]
            or hard_plan.get("initial_train") != INITIAL_TRAIN
            or hard_plan.get("extra_batch") != EXTRA_BATCH
        ):
            raise ValueError("Hard-negative review plan changed")
    Decision(
        reviewer_id=reviewer,
        packet_sha256=digest,
        case_id=cases[0]["case_id"],
        content_sha256=cases[0]["content_sha256"],
        label="OTHER_PHISHING",
        rationale="ID válido",
        reviewed_at=datetime.now(UTC),
    )
    st.session_state["packet"] = {row["case_id"]: row for row in cases}
    st.session_state["packet_sha"] = digest
    case_ids = (
        weak["review_required"]
        if weak
        else (triage["review_required"] if triage else [row["case_id"] for row in cases])
    )
    st.session_state["order"] = random.Random(f"{digest}:{reviewer}").sample(
        case_ids, len(case_ids)
    )
    st.session_state["directory"] = directory
    st.session_state["reviewer"] = reviewer
    st.session_state["triage"] = triage
    st.session_state["triage_hash"] = triage_hash
    st.session_state["weak"] = weak
    st.session_state["weak_hash"] = weak_hash
    st.session_state["hard_plan"] = hard_plan
    st.session_state["hard_hash"] = hard_hash
    st.session_state["active_case_id"] = None
    st.session_state["correct_case"] = None
    st.session_state["train_visible_count"] = INITIAL_TRAIN


triage_path = Path(chosen) / "triage_manifest.json"
triage_hash_on_disk = (
    hashlib.sha256(triage_path.read_bytes()).hexdigest() if triage_path.is_file() else None
)
weak_path = Path(chosen) / "weak_train_manifest.json"
weak_hash_on_disk = (
    hashlib.sha256(weak_path.read_bytes()).hexdigest() if weak_path.is_file() else None
)
hard_path = Path(chosen) / "hard_negative_plan.json"
hard_hash_on_disk = (
    hashlib.sha256(hard_path.read_bytes()).hexdigest() if hard_path.is_file() else None
)
if (
    Path(chosen) == Path(default_dir)
    and (Path(default_dir) / "blind_packet.jsonl").is_file()
    and (
        st.session_state["packet"] is None
        or st.session_state["triage_hash"] != triage_hash_on_disk
        or st.session_state["weak_hash"] != weak_hash_on_disk
        or st.session_state["hard_hash"] != hard_hash_on_disk
    )
):
    try:
        open_packet()
    except OSError, ValueError, KeyError, IndexError:
        st.error("No se pudo verificar el paquete local.")
if load_clicked:
    try:
        open_packet()
    except OSError, ValueError, KeyError, IndexError:
        st.error("No se pudo verificar el paquete. Comprueba el directorio local.")

packet = st.session_state["packet"]
if not packet:
    st.info("Primero genera el paquete con `single_review prepare` y ábrelo aquí.")
    st.stop()

directory = st.session_state["directory"]
digest = st.session_state["packet_sha"]
try:
    decisions = load_decisions(directory / "single_annotations.jsonl", packet_sha256=digest)
    if decisions and next(iter(decisions.values())).reviewer_id != st.session_state["reviewer"]:
        raise ValueError("A second reviewer cannot be mixed into this file")
except ValueError, OSError:
    st.error("Las anotaciones locales no coinciden con el paquete cargado.")
    st.stop()

order = st.session_state["order"]
hard_plan = st.session_state["hard_plan"]
queue = hard_plan["train_review_queue"] if hard_plan else []
if hard_plan:
    reviewed_indexes = [index for index, case_id in enumerate(queue) if case_id in decisions]
    minimum_visible = max(
        INITIAL_TRAIN,
        (max(reviewed_indexes, default=-1) // EXTRA_BATCH + 1) * EXTRA_BATCH,
    )
    st.session_state["train_visible_count"] = max(
        st.session_state["train_visible_count"] or INITIAL_TRAIN, minimum_visible
    )
train_order = queue[: st.session_state["train_visible_count"]] if hard_plan else []
train_done = sum(case_id in decisions for case_id in train_order)

st.title("Revisión rápida BEC", icon=":material/rule:")
progress_left, progress_right = st.columns(2)
progress_left.progress(
    sum(case_id in decisions for case_id in order) / len(order),
    text=f"Evaluación: {sum(case_id in decisions for case_id in order)} / {len(order)}",
)
if hard_plan:
    progress_right.progress(
        train_done / len(train_order), text=f"Entrenamiento: {train_done} / {len(train_order)}"
    )

if hard_plan and train_done == len(train_order) and len(train_order) < len(queue):
    if st.button(f"Añadir {EXTRA_BATCH} casos de entrenamiento", key="add_train_batch"):
        st.session_state["train_visible_count"] = min(len(queue), len(train_order) + EXTRA_BATCH)
        st.rerun()

pending = [case_id for case_id in [*order, *train_order] if case_id not in decisions]
correct = st.session_state["correct_case"]
if correct in decisions:
    active = correct
elif pending:
    active = st.session_state["active_case_id"]
    if active not in pending:
        active = pending[0]
else:
    active = None
st.session_state["active_case_id"] = active

if active is None:
    st.success("No quedan casos pendientes en este paquete. Puedes recargar cuando quieras.")
    st.stop()

if decisions and correct is None:
    if st.button("Corregir el último guardado", key="edit_last", type="tertiary"):
        last = max(decisions.values(), key=lambda item: item.reviewed_at).case_id
        for prefix in ("label_", "type_", "reason_", "rationale_"):
            for key in [
                name for name in st.session_state if str(name).startswith(f"{prefix}{last}")
            ]:
                st.session_state.pop(key, None)
        st.session_state["correct_case"] = last
        st.session_state["active_case_id"] = last
        st.rerun()

case = packet[active]
saved = decisions.get(active)
st.caption(
    f"Pendientes en este paquete: {len(pending)} · texto original en inglés · "
    "guardar avanza solo al siguiente"
)
with st.container(border=True, height=340):
    st.subheader(case["subject"] or "(sin asunto)")
    st.text(case["body"])

if saved and correct == active:
    st.info(f"Estás corrigiendo: estaba como {saved.label}. Guardar reemplaza este caso.")

visible_labels = {
    "Seleccionar": None,
    "BEC · fraude empresarial": "BEC",
    "Otro phishing (no BEC)": "OTHER_PHISHING",
    "No se puede determinar": "UNCERTAIN",
}
existing_choice = next(
    (name for name, value in visible_labels.items() if saved and value == saved.label),
    "Seleccionar",
)
visible_choice = st.radio(
    "Categoría",
    list(visible_labels),
    index=list(visible_labels).index(existing_choice),
    horizontal=True,
    key=f"label_{active}",
)
choice = visible_labels[visible_choice]
bec_type = None
if choice == "BEC":
    visible_types = {
        "Suplantación de directivo": ExpectedBECType.EXECUTIVE_IMPERSONATION,
        "Fraude de proveedor": ExpectedBECType.VENDOR_FRAUD,
        "Cambio de cuenta bancaria": ExpectedBECType.BANK_ACCOUNT_CHANGE,
        "Solicitud de datos sensibles": ExpectedBECType.SENSITIVE_DATA_REQUEST,
        "Otro tipo BEC": ExpectedBECType.OTHER,
    }
    selected_type = st.selectbox(
        "Subtipo BEC",
        ["Seleccionar", *visible_types],
        index=next(
            (
                i
                for i, name in enumerate(["Seleccionar", *visible_types])
                if saved and visible_types.get(name) == saved.bec_type
            ),
            0,
        ),
        key=f"type_{active}",
    )
    bec_type = visible_types.get(selected_type)

reasons = {
    "BEC": [
        "Seleccionar evidencia o escribir la razón",
        "Suplanta a un directivo y solicita una acción empresarial sensible.",
        "Suplanta a un proveedor y solicita pago o cambio de cuenta.",
        "Suplanta una cuenta de trabajo para solicitar datos sensibles.",
    ],
    "OTHER_PHISHING": [
        "Seleccionar evidencia o escribir la razón",
        "Pide credenciales o verificar una cuenta personal; no solicita acción empresarial.",
        "Enlace de entrega, servicio o compra personal sin relación empresarial BEC.",
        "Mensaje genérico de phishing sin suplantación de directivo o proveedor.",
    ],
    "UNCERTAIN": [
        "Seleccionar evidencia o escribir la razón",
        "El texto no ofrece contexto suficiente para diferenciar BEC de otro phishing.",
        "El mensaje resulta ambiguo aun después de leerlo o traducirlo.",
    ],
}
options = reasons.get(choice, ["Primero selecciona una categoría"])
default_reason = options.index(saved.rationale) if saved and saved.rationale in options else 0
quick_reason = st.selectbox(
    "Motivo",
    options,
    index=default_reason,
    key=f"reason_{active}_{choice}",
)
written_reason = st.text_area(
    "Detalle (opcional si elegiste un motivo)",
    value=saved.rationale if saved else "",
    max_chars=500,
    height=68,
    key=f"rationale_{active}",
)
rationale = written_reason.strip() or (quick_reason if quick_reason in options[1:] else "")


def skip_case() -> None:
    current = st.session_state.get("active_case_id")
    position = pending.index(current) if current in pending else 0
    following = [
        case_id for case_id in pending[position + 1 :] + pending[:position] if case_id != current
    ]
    st.session_state["correct_case"] = None
    st.session_state["active_case_id"] = following[0] if following else current


save_col, skip_col = st.columns([2, 1])
with save_col:
    save_clicked = st.button(
        "Guardar y siguiente",
        type="primary",
        key="save_review",
        width="stretch",
        disabled=choice is None or (choice == "BEC" and bec_type is None) or len(rationale) < 4,
    )
with skip_col:
    st.button("Saltar", key="next_case", width="stretch", on_click=skip_case)

if save_clicked:
    try:
        decision = Decision(
            reviewer_id=st.session_state["reviewer"],
            packet_sha256=digest,
            case_id=active,
            content_sha256=case["content_sha256"],
            label=cast(Literal["BEC", "OTHER_PHISHING", "UNCERTAIN"], choice),
            bec_type=bec_type,
            rationale=rationale.strip(),
            reviewed_at=datetime.now(UTC),
        )
        save_decision(directory, decision)
        updated = {**decisions, active: decision}
        remaining = [case_id for case_id in [*order, *train_order] if case_id not in updated]
        st.session_state["correct_case"] = None
        st.session_state["active_case_id"] = remaining[0] if remaining else None
        st.rerun()
    except ValueError, OSError:
        st.error("No se pudo guardar: verifica el paquete y el directorio privado.")
