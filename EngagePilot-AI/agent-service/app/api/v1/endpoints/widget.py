from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.customer_session import (
    CustomerSessionClaims,
    create_customer_session_token,
    decode_customer_session_token,
)
from app.auth.exceptions import AuthenticationError
from app.db.session import get_database_session
from app.repositories.agent_run import agent_run_repository
from app.schemas.capability_execution import CapabilityExecutionCancel
from app.schemas.chat import ConversationChatRequest
from app.schemas.conversation import ConversationCreate, ConversationMessageCreate
from app.schemas.widget import (
    WidgetActionRequest,
    WidgetChatRequest,
    WidgetChatResponse,
    WidgetPublicConfigResponse,
    WidgetQuickAction,
    WidgetSessionRequest,
    WidgetSessionResponse,
)
from app.services.agent_response import (
    AgentResponseConflictError,
    AgentResponseProcessingError,
    AgentResponseValidationError,
)
from app.services.agent_run import (
    AgentRunMessageNotFoundError,
    AgentRunNotFoundError,
    AgentRunProcessingError,
    AgentRunValidationError,
)
from app.services.capability_execution import (
    CapabilityExecutionConflictError,
    CapabilityExecutionNotFoundError,
    capability_execution_service,
)
from app.services.chat import conversation_chat_service
from app.services.connected_system import (
    ConnectedSystemNotFoundError,
    connected_system_service,
)
from app.services.conversation import (
    ConversationConflictError,
    ConversationConnectionNotFoundError,
    ConversationNotFoundError,
    ConversationOrganizationNotFoundError,
    ConversationValidationError,
    conversation_service,
)


router = APIRouter(
    prefix="/widget",
    tags=["Customer Widget"],
)


GUEST_WIDGET_CAPABILITIES = [
    "products.search",
    "inventory.check",
]

DEFAULT_QUICK_ACTIONS = [
    WidgetQuickAction(
        label="Find products",
        prompt="What products are available?",
    ),
    WidgetQuickAction(
        label="Check stock",
        prompt="Check stock for a product",
    ),
    WidgetQuickAction(
        label="Return policy",
        prompt="What is your return policy?",
    ),
]


def _widget_settings(connection_settings: object) -> dict:
    if not isinstance(connection_settings, dict):
        return {}

    raw_widget = connection_settings.get("widget")
    return raw_widget if isinstance(raw_widget, dict) else {}


def _normalize_origin(value: str | None) -> str | None:
    if not isinstance(value, str):
        return None

    normalized = value.strip().rstrip("/")
    return normalized or None


def _is_local_origin(origin: str) -> bool:
    return origin.startswith(
        (
            "http://localhost:",
            "https://localhost:",
            "http://127.0.0.1:",
            "https://127.0.0.1:",
        )
    )


def _require_allowed_widget_origin(
    *,
    request: Request,
    connection_settings: object,
) -> None:
    """
    Enforce the per-connection browser-origin allowlist when configured.

    Requests without an Origin header are allowed so server-to-server and
    CLI verification remain possible. Browser preflight still relies on the
    service-level CORS allowlist, while this check binds the actual request to
    the selected connected system.
    """

    origin = _normalize_origin(
        request.headers.get("origin")
    )

    if origin is None:
        return

    widget_settings = _widget_settings(
        connection_settings
    )

    raw_allowed_origins = widget_settings.get(
        "allowed_origins",
        [],
    )

    allowed_origins = {
        normalized
        for raw_origin in (
            raw_allowed_origins
            if isinstance(raw_allowed_origins, list)
            else []
        )
        if (
            normalized := _normalize_origin(
                raw_origin
                if isinstance(raw_origin, str)
                else None
            )
        )
    }

    if allowed_origins:
        if origin not in allowed_origins:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "This website origin is not allowed to use "
                    "the selected EngagePilot widget."
                ),
            )
        return

    if _is_local_origin(origin):
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=(
            "Widget allowed_origins must be configured for this "
            "connected system before production browser use."
        ),
    )


async def _get_ready_widget_connection(
    session: AsyncSession,
    *,
    connection_id: UUID,
    request: Request,
):
    try:
        connection = await connected_system_service.get(
            session,
            connection_id,
        )
    except ConnectedSystemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if not connection.is_active or connection.status != "connected":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This connected system is not ready for the "
                "customer widget."
            ),
        )

    widget_settings = _widget_settings(
        connection.settings
    )

    if widget_settings.get("enabled") is False:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The customer widget is disabled for this store.",
        )

    _require_allowed_widget_origin(
        request=request,
        connection_settings=connection.settings,
    )

    return connection


def _safe_page_metadata(page) -> dict[str, str]:
    if page is None:
        return {}

    metadata: dict[str, str] = {}

    if page.url:
        metadata["url"] = page.url

    if page.title:
        metadata["title"] = page.title

    return metadata


async def _validate_widget_session(
    session: AsyncSession,
    *,
    customer_session_token: str | None,
    session_id: UUID,
    connection_id: UUID | None = None,
) -> tuple[CustomerSessionClaims, object]:
    if not customer_session_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "A valid EngagePilot customer widget session "
                "token is required."
            ),
        )

    try:
        claims = decode_customer_session_token(
            customer_session_token
        )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    if claims.conversation_id != session_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The widget session token does not match this session.",
        )

    if (
        connection_id is not None
        and claims.connected_system_id != connection_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "The widget session token does not belong to the "
                "selected connected system."
            ),
        )

    try:
        conversation = await conversation_service.get(
            session,
            session_id,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if (
        conversation.id != claims.conversation_id
        or conversation.organization_id != claims.organization_id
        or conversation.connected_system_id
        != claims.connected_system_id
        or str(conversation.external_customer_id or "").strip()
        != claims.external_customer_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "The widget session token does not belong to this "
                "conversation."
            ),
        )

    return claims, conversation


def _serialize_widget_chat_result(result) -> WidgetChatResponse:
    agent_run = result.agent_run
    assistant_message = result.assistant_message

    if assistant_message is not None:
        text = assistant_message.content
        message_type = assistant_message.message_type
    elif agent_run.processing_status == "failed":
        text = (
            agent_run.processing_error_message
            or agent_run.error_message
            or "EngagePilot could not process that request."
        )
        message_type = "error"
    else:
        text = "EngagePilot is processing your request."
        message_type = "text"

    confirmation_required = (
        agent_run.processing_status
        == "awaiting_customer_confirmation"
    )

    if confirmation_required:
        response_type: Literal[
            "text",
            "confirmation",
            "error",
        ] = "confirmation"
    elif message_type == "error" or agent_run.processing_status == "failed":
        response_type = "error"
    else:
        response_type = "text"

    return WidgetChatResponse(
        type=response_type,
        message_type=message_type,
        text=text,
        message=text,
        route=agent_run.route,
        capability_key=agent_run.capability_key,
        processing_status=agent_run.processing_status,
        confirmation_required=confirmation_required,
        execution_id=(
            agent_run.capability_execution_id
            if confirmation_required
            else None
        ),
        conversation_id=agent_run.conversation_id,
        agent_run_id=agent_run.id,
        metadata={
            "identity_mode": "guest"
            if str(
                result.user_message.message_metadata.get(
                    "widget_session_mode",
                    "",
                )
            ).casefold()
            == "guest"
            else "verified",
        },
    )


async def _run_widget_chat(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    content: str,
    external_customer_id: str,
    page_metadata: dict[str, str] | None = None,
) -> WidgetChatResponse:
    message_metadata = {
        "identity_source": "signed_customer_session",
        "external_customer_id": external_customer_id,
    }

    if external_customer_id.startswith("guest:"):
        message_metadata.update(
            {
                "widget_session_mode": "guest",
                "customer_identity_verified": False,
            }
        )
    else:
        message_metadata.update(
            {
                "widget_session_mode": "verified",
                "customer_identity_verified": True,
                "verified_customer_id": external_customer_id,
            }
        )

    if page_metadata:
        message_metadata["page"] = page_metadata

    try:
        result = await conversation_chat_service.send_message(
            session,
            conversation_id=conversation_id,
            payload=ConversationChatRequest(
                sender_type="customer",
                content=content,
                message_metadata=message_metadata,
            ),
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except AgentRunMessageNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except AgentRunNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (
        ConversationConflictError,
        AgentResponseConflictError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (
        AgentRunValidationError,
        AgentResponseValidationError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except (
        AgentRunProcessingError,
        AgentResponseProcessingError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return _serialize_widget_chat_result(
        result
    )


@router.get(
    "/config/{connection_id}",
    response_model=WidgetPublicConfigResponse,
    summary="Get public customer widget configuration",
)
async def get_widget_config(
    connection_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_database_session),
) -> WidgetPublicConfigResponse:
    connection = await _get_ready_widget_connection(
        session,
        connection_id=connection_id,
        request=request,
    )

    widget_settings = _widget_settings(
        connection.settings
    )

    position = widget_settings.get(
        "position",
        "bottom-right",
    )
    if position not in {"bottom-right", "bottom-left"}:
        position = "bottom-right"

    raw_quick_actions = widget_settings.get(
        "quick_actions"
    )
    quick_actions: list[WidgetQuickAction] = []

    if isinstance(raw_quick_actions, list):
        for item in raw_quick_actions[:8]:
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or "").strip()
            prompt = str(item.get("prompt") or "").strip()
            if label and prompt:
                quick_actions.append(
                    WidgetQuickAction(
                        label=label[:80],
                        prompt=prompt[:500],
                    )
                )

    if not quick_actions:
        quick_actions = list(DEFAULT_QUICK_ACTIONS)

    return WidgetPublicConfigResponse(
        connection_id=connection.id,
        enabled=True,
        connection_name=connection.name,
        brand_name=str(
            widget_settings.get("brand_name")
            or "EngagePilot"
        )[:80],
        welcome_message=str(
            widget_settings.get("welcome_message")
            or "Hi! How can I help you today?"
        )[:500],
        accent=str(
            widget_settings.get("accent")
            or "#C6FF3D"
        )[:30],
        position=position,
        quick_actions=quick_actions,
        guest_capabilities=list(
            GUEST_WIDGET_CAPABILITIES
        ),
        authenticated_customer_capabilities=True,
    )


@router.post(
    "/session",
    response_model=WidgetSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a guest customer widget session",
)
async def create_widget_session(
    payload: WidgetSessionRequest,
    request: Request,
    session: AsyncSession = Depends(get_database_session),
) -> WidgetSessionResponse:
    connection = await _get_ready_widget_connection(
        session,
        connection_id=payload.connection_id,
        request=request,
    )

    guest_id = f"guest:{uuid4()}"

    conversation_metadata = {
        "actor_type": "customer",
        "identity_source": "engagepilot_widget_guest",
        "customer_identity_verified": False,
        "widget_session_mode": "guest",
        "page": _safe_page_metadata(payload.page),
    }

    try:
        conversation = await conversation_service.create(
            session,
            ConversationCreate(
                organization_id=connection.organization_id,
                connected_system_id=connection.id,
                external_customer_id=guest_id,
                title="Website visitor",
                channel="widget",
                preferred_language=payload.preferred_language,
                conversation_metadata=conversation_metadata,
            ),
        )
    except ConversationOrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ConversationConnectionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ConversationValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    try:
        customer_token, expires_at = create_customer_session_token(
            external_customer_id=guest_id,
            conversation_id=conversation.id,
            organization_id=conversation.organization_id,
            connected_system_id=conversation.connected_system_id,
        )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return WidgetSessionResponse(
        connection_id=conversation.connected_system_id,
        conversation_id=conversation.id,
        session_id=conversation.id,
        customer_session_token=customer_token,
        session_token=customer_token,
        expires_at=expires_at,
        identity_mode="guest",
    )


@router.post(
    "/chat",
    response_model=WidgetChatResponse,
    summary="Send a customer widget message",
)
async def send_widget_chat(
    payload: WidgetChatRequest,
    request: Request,
    customer_session_token: Annotated[
        str | None,
        Header(alias="X-EngagePilot-Customer-Token"),
    ] = None,
    session: AsyncSession = Depends(get_database_session),
) -> WidgetChatResponse:
    connection = await _get_ready_widget_connection(
        session,
        connection_id=payload.connection_id,
        request=request,
    )

    claims, _conversation = await _validate_widget_session(
        session,
        customer_session_token=customer_session_token,
        session_id=payload.session_id,
        connection_id=connection.id,
    )

    return await _run_widget_chat(
        session,
        conversation_id=payload.session_id,
        content=payload.message,
        external_customer_id=claims.external_customer_id,
        page_metadata=_safe_page_metadata(payload.page),
    )


@router.post(
    "/actions/{decision}",
    response_model=WidgetChatResponse,
    summary="Confirm or cancel a pending customer widget action",
)
async def resolve_widget_action(
    decision: Literal["confirm", "cancel"],
    payload: WidgetActionRequest,
    request: Request,
    customer_session_token: Annotated[
        str | None,
        Header(alias="X-EngagePilot-Customer-Token"),
    ] = None,
    session: AsyncSession = Depends(get_database_session),
) -> WidgetChatResponse:
    claims, conversation = await _validate_widget_session(
        session,
        customer_session_token=customer_session_token,
        session_id=payload.session_id,
    )

    await _get_ready_widget_connection(
        session,
        connection_id=claims.connected_system_id,
        request=request,
    )

    pending_run = (
        await agent_run_repository.get_single_pending_customer_confirmation(
            session,
            conversation_id=conversation.id,
        )
    )

    if pending_run is None or pending_run.capability_execution_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="There is no customer action awaiting confirmation.",
        )

    pending_execution_id = pending_run.capability_execution_id
    pending_capability_key = pending_run.capability_key

    if (
        payload.execution_id is not None
        and payload.execution_id != pending_execution_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The selected widget action is no longer the current "
                "pending confirmation."
            ),
        )

    if decision == "confirm":
        return await _run_widget_chat(
            session,
            conversation_id=conversation.id,
            content="Yes, confirm",
            external_customer_id=claims.external_customer_id,
        )

    pending_run_id = pending_run.id

    try:
        await capability_execution_service.cancel(
            session,
            pending_execution_id,
            CapabilityExecutionCancel(
                reason=(
                    "Cancelled by the customer from the EngagePilot "
                    "widget."
                )
            ),
        )
    except CapabilityExecutionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except CapabilityExecutionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    current_run = await agent_run_repository.get_by_id(
        session,
        pending_run_id,
    )

    if current_run is not None:
        now = datetime.now(UTC)
        current_run.processing_status = "completed"
        current_run.completed_at = now
        current_run.processed_at = now
        current_run.run_metadata = {
            **(current_run.run_metadata or {}),
            "customer_cancelled_confirmation": True,
            "cancelled_execution_id": str(pending_execution_id),
        }
        await session.commit()
        await session.refresh(current_run)

    assistant_message = await conversation_service.create_message(
        session,
        conversation_id=conversation.id,
        payload=ConversationMessageCreate(
            sender_type="assistant",
            message_type="text",
            content="Action cancelled.",
            message_metadata={
                "generated_by": "widget_action_cancel",
                "capability_execution_id": str(pending_execution_id),
                "agent_run_id": str(pending_run_id),
            },
        ),
    )

    return WidgetChatResponse(
        type="text",
        message_type=assistant_message.message_type,
        text=assistant_message.content,
        message=assistant_message.content,
        route=current_run.route if current_run is not None else "tool",
        capability_key=(
            current_run.capability_key
            if current_run is not None
            else pending_capability_key
        ),
        processing_status="completed",
        confirmation_required=False,
        execution_id=None,
        conversation_id=conversation.id,
        agent_run_id=pending_run_id,
        metadata={"action_cancelled": True},
    )
