from enum import StrEnum
from ipaddress import ip_address as parse_ip
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import AuditLog, User


class AuditAction(StrEnum):
    ADMIN_BOOTSTRAPPED = "ADMIN_BOOTSTRAPPED"
    USER_CREATED = "USER_CREATED"
    USER_UPDATED = "USER_UPDATED"
    USER_PASSWORD_CHANGED = "USER_PASSWORD_CHANGED"
    LOGIN_SUCCEEDED = "LOGIN_SUCCEEDED"
    LOGIN_FAILED = "LOGIN_FAILED"
    LOGIN_INACTIVE = "LOGIN_INACTIVE"
    LOGOUT = "LOGOUT"
    PAGE_VIEW = "PAGE_VIEW"
    RBAC_DENIED = "RBAC_DENIED"
    EMAIL_INGESTED = "EMAIL_INGESTED"
    EMAIL_ANALYZED = "EMAIL_ANALYZED"
    EMAIL_ANALYSIS_FAILED = "EMAIL_ANALYSIS_FAILED"
    BEC_ALERT_CLAIMED = "BEC_ALERT_CLAIMED"
    BEC_ALERT_RELEASED = "BEC_ALERT_RELEASED"
    BEC_ALERT_CONFIRMED = "BEC_ALERT_CONFIRMED"
    BEC_ALERT_FALSE_POSITIVE = "BEC_ALERT_FALSE_POSITIVE"
    BEC_ALERT_CREATED = "BEC_ALERT_CREATED"
    EXECUTIVE_CREATED = "EXECUTIVE_CREATED"
    EXECUTIVE_UPDATED = "EXECUTIVE_UPDATED"
    EXECUTIVE_DEACTIVATED = "EXECUTIVE_DEACTIVATED"
    EXECUTIVE_REACTIVATED = "EXECUTIVE_REACTIVATED"
    VENDOR_CREATED = "VENDOR_CREATED"
    VENDOR_UPDATED = "VENDOR_UPDATED"
    VENDOR_DEACTIVATED = "VENDOR_DEACTIVATED"
    VENDOR_REACTIVATED = "VENDOR_REACTIVATED"
    MAILBOX_CREATED = "MAILBOX_CREATED"
    MAILBOX_UPDATED = "MAILBOX_UPDATED"
    MAILBOX_DISCONNECTED = "MAILBOX_DISCONNECTED"
    ASSISTANT_COMMAND = "ASSISTANT_COMMAND"


class AuditReason(StrEnum):
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    INACTIVE_USER = "INACTIVE_USER"
    ROLE_NOT_ALLOWED = "ROLE_NOT_ALLOWED"


def record_security_event(
    session: Session,
    action: AuditAction,
    *,
    actor: User | None = None,
    peer: str | None = None,
    reason: AuditReason | None = None,
) -> AuditLog:
    # Accept only fixed internal metadata, never request bodies or arbitrary details.
    if not isinstance(action, AuditAction) or (
        reason is not None and not isinstance(reason, AuditReason)
    ):
        raise ValueError("Security audit metadata must use predefined events and reasons")
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    event = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        action=action.value,
        resource_type="user" if actor else None,
        resource_id=actor.id if actor else None,
        ip_address=address,
        details={"reason": reason.value} if reason else None,
    )
    session.add(event)
    return event


AUDITED_PAGES = {
    "/",
    "/alerts",
    "/alerts/:alertId",
    "/emails",
    "/emails/:emailId",
    "/executives",
    "/vendors",
    "/reports",
    "/audit",
    "/users",
    "/account",
}


def record_page_view(
    session: Session, *, actor: User, route: str, peer: str | None = None
) -> AuditLog:
    if route not in AUDITED_PAGES:
        raise ValueError("Invalid audited page")
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    event = AuditLog(
        actor_user_id=actor.id,
        actor_role=actor.role,
        action=AuditAction.PAGE_VIEW.value,
        resource_type="page",
        ip_address=address,
        details={"route": route},
    )
    session.add(event)
    return event


CONTEXT_FIELDS = {
    "executive": {
        "name",
        "position",
        "department",
        "email",
        "is_active",
        "responsibilities",
        "allowed_actions",
    },
    "vendor": {
        "name",
        "domain",
        "contact_email",
        "bank_account_reference",
        "is_active",
        "responsibilities",
        "allowed_actions",
    },
}


def record_context_event(
    session: Session,
    action: AuditAction,
    *,
    actor: User,
    resource_type: str,
    resource_id: UUID,
    changed_fields: set[str] | None = None,
    peer: str | None = None,
) -> AuditLog:
    # Only allow field NAMES. No values or arbitrary request details reach JSONB.
    if (
        resource_type not in CONTEXT_FIELDS
        or not isinstance(action, AuditAction)
        or action.value
        not in {
            f"{resource_type.upper()}_{suffix}"
            for suffix in ("CREATED", "UPDATED", "DEACTIVATED", "REACTIVATED")
        }
        or (changed_fields is not None and not changed_fields <= CONTEXT_FIELDS[resource_type])
    ):
        raise ValueError("Invalid context audit metadata")
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    event = AuditLog(
        actor_user_id=actor.id,
        actor_role=actor.role,
        action=action.value,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=address,
        details={"changed_fields": ",".join(sorted(changed_fields))} if changed_fields else None,
    )
    session.add(event)
    return event


def record_email_ingested(
    session: Session, *, actor: User | None, email_id: UUID, peer: str | None = None
) -> AuditLog:
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    event = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        action=AuditAction.EMAIL_INGESTED.value,
        resource_type="email",
        resource_id=email_id,
        ip_address=address,
        details=None,
    )
    session.add(event)
    return event


def record_analysis_event(
    session: Session,
    action: AuditAction,
    *,
    actor: User | None,
    analysis_id: UUID,
    peer: str | None = None,
) -> AuditLog:
    if action not in {AuditAction.EMAIL_ANALYZED, AuditAction.EMAIL_ANALYSIS_FAILED}:
        raise ValueError("Invalid analysis audit action")
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    event = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        action=action.value,
        resource_type="email_analysis",
        resource_id=analysis_id,
        ip_address=address,
        details=None,
    )
    session.add(event)
    return event


def record_alert_created(
    session: Session, *, actor: User | None, alert_id: UUID, peer: str | None = None
) -> AuditLog:
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    event = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        action=AuditAction.BEC_ALERT_CREATED.value,
        resource_type="bec_alert",
        resource_id=alert_id,
        ip_address=address,
        details=None,
    )
    session.add(event)
    return event


def record_alert_review(
    session: Session, action: AuditAction, *, actor: User, alert_id: UUID, peer: str | None = None
) -> AuditLog:
    if action not in {
        AuditAction.BEC_ALERT_CLAIMED,
        AuditAction.BEC_ALERT_RELEASED,
        AuditAction.BEC_ALERT_CONFIRMED,
        AuditAction.BEC_ALERT_FALSE_POSITIVE,
    }:
        raise ValueError("Invalid review event")
    event = record_alert_created(session, actor=actor, alert_id=alert_id, peer=peer)
    event.action = action.value
    return event


ASSISTANT_INTENTS = {
    "SET_THEME",
    "SET_LANGUAGE",
    "NAVIGATE",
    "OPEN_ALERT",
    "HELP",
    "SUMMARIZE_DASHBOARD",
    "UNKNOWN",
}
ASSISTANT_SOURCES = {"text", "voice"}
ASSISTANT_LOCALES = {"es", "en"}
ASSISTANT_ERROR_CODES = {
    "INPUT_INVALID",
    "LLM_NOT_CONFIGURED",
    "LLM_TIMEOUT",
    "LLM_RATE_LIMITED",
    "LLM_PROVIDER_ERROR",
    "LLM_INVALID_OUTPUT",
}


def record_assistant_event(
    session: Session,
    *,
    actor: User,
    intent: str,
    source: str,
    locale: str,
    success: bool,
    error_code: str | None = None,
    peer: str | None = None,
) -> AuditLog:
    # Only fixed classifier metadata. The user message and the model reply never reach JSONB.
    if (
        intent not in ASSISTANT_INTENTS
        or source not in ASSISTANT_SOURCES
        or locale not in ASSISTANT_LOCALES
        or (error_code is not None and error_code not in ASSISTANT_ERROR_CODES)
    ):
        raise ValueError("Invalid assistant audit metadata")
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    details = {
        "intent": intent,
        "source": source,
        "locale": locale,
        "success": "true" if success else "false",
    }
    if error_code is not None:
        details["error_code"] = error_code
    event = AuditLog(
        actor_user_id=actor.id,
        actor_role=actor.role,
        action=AuditAction.ASSISTANT_COMMAND.value,
        resource_type="assistant",
        resource_id=None,
        ip_address=address,
        details=details,
    )
    session.add(event)
    return event


def record_mailbox_event(
    session: Session,
    action: AuditAction,
    *,
    actor: User,
    mailbox_id: UUID,
    peer: str | None = None,
) -> AuditLog:
    if action not in {
        AuditAction.MAILBOX_CREATED,
        AuditAction.MAILBOX_UPDATED,
        AuditAction.MAILBOX_DISCONNECTED,
    }:
        raise ValueError("Invalid mailbox audit action")
    try:
        address = str(parse_ip(peer)) if peer else None
    except ValueError:
        address = None
    event = AuditLog(
        actor_user_id=actor.id,
        actor_role=actor.role,
        action=action.value,
        resource_type="mailbox",
        resource_id=mailbox_id,
        ip_address=address,
        details=None,
    )
    session.add(event)
    return event
