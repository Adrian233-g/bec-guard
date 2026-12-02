from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Locale = Literal["es", "en"]
Theme = Literal["light", "dark"]
Route = Literal[
    "/",
    "/alerts",
    "/emails",
    "/executives",
    "/vendors",
    "/reports",
    "/audit",
    "/users",
    "/account",
]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Reply = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
AlertId = Annotated[
    str,
    StringConstraints(
        pattern=(
            r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
        )
    ),
]


class AssistantIntent(StrEnum):
    SET_THEME = "SET_THEME"
    SET_LANGUAGE = "SET_LANGUAGE"
    NAVIGATE = "NAVIGATE"
    OPEN_ALERT = "OPEN_ALERT"
    HELP = "HELP"
    SUMMARIZE_DASHBOARD = "SUMMARIZE_DASHBOARD"
    UNKNOWN = "UNKNOWN"


class AssistantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: Message
    locale: Locale = "es"
    screen: Annotated[str, StringConstraints(max_length=200)] | None = None
    source: Literal["text", "voice"] = "text"


class AssistantDecision(BaseModel):
    """Provider output. The model classifies; it never executes or writes prose."""

    model_config = ConfigDict(extra="forbid")

    intent: AssistantIntent
    theme: Theme | None = None
    language: Locale | None = None
    route: Route | None = None
    alert_id: AlertId | None = None


class AssistantArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Theme | None = None
    language: Locale | None = None
    route: Route | None = None
    alert_id: str | None = None


class AssistantCommand(BaseModel):
    intent: AssistantIntent
    args: AssistantArgs = Field(default_factory=AssistantArgs)
    reply: Reply
    requires_confirmation: bool = False
