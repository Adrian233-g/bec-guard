from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy import func, select

from app.api.dependencies import require_roles
from app.api.emails import Database
from app.core.config import AssistantSettings
from app.models import AuditLog, Role, User
from app.schemas.assistant import AssistantCommand, AssistantRequest
from app.services.assistant import AssistantInputError, AssistantService
from app.services.audit import AuditAction, record_assistant_event
from app.services.semantic_analysis import LLMErrorCode, SemanticAnalysisError

router = APIRouter(prefix="/api/assistant", tags=["Assistant"])
AnyUser = Annotated[User, Depends(require_roles(Role.ADMIN, Role.ANALYST, Role.EMPLOYEE))]


def get_assistant_settings() -> AssistantSettings:
    try:
        return AssistantSettings()
    except ValidationError:
        raise HTTPException(503, "Assistant unavailable") from None


def get_assistant_service(
    settings: Annotated[AssistantSettings, Depends(get_assistant_settings)],
) -> AssistantService:
    return AssistantService(settings)


@router.post("/command", response_model=AssistantCommand)
def command(
    payload: AssistantRequest,
    session: Database,
    actor: AnyUser,
    request: Request,
    settings: Annotated[AssistantSettings, Depends(get_assistant_settings)],
    service: Annotated[AssistantService, Depends(get_assistant_service)],
):
    if not settings.assistant_enabled:
        raise HTTPException(503, "Assistant unavailable")

    peer = request.client.host if request.client else None
    window_start = datetime.now(UTC) - timedelta(minutes=1)
    used = (
        session.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(
                AuditLog.actor_user_id == actor.id,
                AuditLog.action == AuditAction.ASSISTANT_COMMAND.value,
                AuditLog.created_at >= window_start,
            )
        )
        or 0
    )
    if used >= settings.assistant_rate_limit_per_minute:
        raise HTTPException(429, "Assistant rate limit exceeded")

    try:
        result = service.interpret(payload.message, locale=payload.locale, screen=payload.screen)
    except AssistantInputError:
        record_assistant_event(
            session,
            actor=actor,
            intent="UNKNOWN",
            source=payload.source,
            locale=payload.locale,
            success=False,
            error_code="INPUT_INVALID",
            peer=peer,
        )
        session.commit()
        raise HTTPException(400, "Invalid assistant message") from None
    except SemanticAnalysisError as error:
        record_assistant_event(
            session,
            actor=actor,
            intent="UNKNOWN",
            source=payload.source,
            locale=payload.locale,
            success=False,
            error_code=error.code.value,
            peer=peer,
        )
        session.commit()
        if error.code == LLMErrorCode.NOT_CONFIGURED:
            raise HTTPException(503, "Assistant unavailable") from None
        if error.code == LLMErrorCode.RATE_LIMITED:
            raise HTTPException(429, "Assistant rate limit exceeded") from None
        raise HTTPException(502, "Assistant provider error") from None

    record_assistant_event(
        session,
        actor=actor,
        intent=result.intent.value,
        source=payload.source,
        locale=payload.locale,
        success=True,
        peer=peer,
    )
    session.commit()
    return result
