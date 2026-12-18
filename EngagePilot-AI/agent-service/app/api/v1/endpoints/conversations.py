from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Header,
    Query,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import (
    CurrentUser,
    OptionalCurrentUser,
)
from app.api.dependencies.customer_session import (
    TrustedStoreBackendDependency,
)
from app.api.dependencies.organization_access import (
    ORGANIZATION_MANAGE_ROLES,
    ORGANIZATION_READ_ROLES,
    require_connection_roles,
    require_organization_roles,
)
from app.auth.customer_session import (
    create_customer_session_token,
    decode_customer_session_token,
)
from app.auth.exceptions import AuthenticationError
from app.db.session import get_database_session
from app.schemas.agent_run import AgentRunRead
from app.schemas.chat import (
    ConversationChatRequest,
    ConversationChatResponse,
)
from app.schemas.customer_session import (
    CustomerSessionBootstrapRequest,
    CustomerSessionBootstrapResponse,
)
from app.schemas.conversation import (
    ConversationCreate,
    ConversationMessageCreate,
    ConversationMessageRead,
    ConversationRead,
    ConversationStatus,
    ConversationUpdate,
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
from app.services.chat import (
    conversation_chat_service,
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
    tags=["Conversations"],
)


@router.post(
    "/conversations/",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a conversation",
)
async def create_conversation(
    payload: ConversationCreate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConversationRead:
    """Create an authenticated owner/admin conversation."""

    await require_connection_roles(
        session,
        connection_id=payload.connected_system_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    trusted_metadata = dict(
        payload.conversation_metadata or {}
    )

    for identity_key in (
        "external_customer_id",
        "verified_customer_id",
        "customer_id",
        "owner_id",
        "user_id",
        "sender_id",
        "identity_source",
    ):
        trusted_metadata.pop(
            identity_key,
            None,
        )

    trusted_metadata.update(
        {
            "actor_type": "owner",
            "owner_id": str(current_user.id),
            "identity_source": "authenticated_platform_user",
        }
    )

    trusted_payload = payload.model_copy(
        update={
            "external_customer_id": None,
            "conversation_metadata": trusted_metadata,
        }
    )

    try:
        conversation = await conversation_service.create(
            session,
            trusted_payload,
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

    return ConversationRead.model_validate(
        conversation
    )


@router.post(
    "/customer-sessions/bootstrap/",
    response_model=CustomerSessionBootstrapResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Bootstrap a verified customer conversation session",
)
async def bootstrap_customer_session(
    payload: CustomerSessionBootstrapRequest,
    store_backend: TrustedStoreBackendDependency,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CustomerSessionBootstrapResponse:
    """Create customer chat state from a trusted store backend."""

    trusted_metadata = dict(
        payload.conversation_metadata or {}
    )

    for identity_key in (
        "external_customer_id",
        "verified_customer_id",
        "customer_id",
        "owner_id",
        "user_id",
        "sender_id",
        "identity_source",
    ):
        trusted_metadata.pop(
            identity_key,
            None,
        )

    trusted_metadata.update(
        {
            "actor_type": "customer",
            "verified_customer_id": payload.external_customer_id,
            "identity_source": "verified_store_backend",
            "customer_identity_verified": True,
            "widget_session_mode": "verified",
        }
    )

    try:
        conversation = await conversation_service.create(
            session,
            ConversationCreate(
                organization_id=store_backend.organization_id,
                connected_system_id=store_backend.connection_id,
                external_customer_id=payload.external_customer_id,
                title=payload.title,
                channel="widget",
                preferred_language=payload.preferred_language,
                conversation_metadata=trusted_metadata,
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
        customer_token, expires_at = (
            create_customer_session_token(
                external_customer_id=payload.external_customer_id,
                conversation_id=conversation.id,
                organization_id=conversation.organization_id,
                connected_system_id=conversation.connected_system_id,
            )
        )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return CustomerSessionBootstrapResponse(
        conversation=ConversationRead.model_validate(
            conversation
        ),
        customer_token=customer_token,
        expires_at=expires_at,
    )


@router.get(
    "/organizations/{organization_id}/conversations/",
    response_model=list[ConversationRead],
    summary="List organization conversations",
)
async def list_organization_conversations(
    organization_id: UUID,
    current_user: CurrentUser,
    conversation_status: Annotated[
        ConversationStatus | None,
        Query(alias="status"),
    ] = None,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 50,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> list[ConversationRead]:
    """Return conversations belonging to an organization."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_READ_ROLES,
    )

    try:
        conversations = (
            await conversation_service.list_by_organization(
                session,
                organization_id=organization_id,
                status=conversation_status,
                offset=offset,
                limit=limit,
            )
        )

    except ConversationOrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return [
        ConversationRead.model_validate(conversation)
        for conversation in conversations
    ]


@router.get(
    "/conversations/{conversation_id}/",
    response_model=ConversationRead,
    summary="Get a conversation",
)
async def get_conversation(
    conversation_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConversationRead:
    """Return one conversation."""

    try:
        conversation = await _get_authorized_conversation(
            session,
            conversation_id=conversation_id,
            current_user=current_user,
            roles=ORGANIZATION_READ_ROLES,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConversationRead.model_validate(
        conversation
    )


@router.patch(
    "/conversations/{conversation_id}/",
    response_model=ConversationRead,
    summary="Update a conversation",
)
async def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConversationRead:
    """Update conversation settings or status."""

    try:
        await _get_authorized_conversation(
            session,
            conversation_id=conversation_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        conversation = await conversation_service.update(
            session,
            conversation_id=conversation_id,
            payload=payload,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConversationRead.model_validate(
        conversation
    )


@router.post(
    "/conversations/{conversation_id}/chat/",
    response_model=ConversationChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a message through the unified agent chat API",
)
async def send_conversation_chat_message(
    conversation_id: UUID,
    payload: ConversationChatRequest,
    current_user: OptionalCurrentUser,
    customer_session_token: Annotated[
        str | None,
        Header(alias="X-EngagePilot-Customer-Token"),
    ] = None,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConversationChatResponse:
    """Create, route and process one conversation message."""

    try:
        conversation = await conversation_service.get(
            session,
            conversation_id,
        )

        if payload.sender_type == "customer":
            if not customer_session_token:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=(
                        "Customer chat messages require a verified "
                        "customer session token."
                    ),
                )

            try:
                customer_claims = decode_customer_session_token(
                    customer_session_token
                )
            except AuthenticationError as exc:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=str(exc),
                ) from exc

            conversation_customer_id = str(
                conversation.external_customer_id or ""
            ).strip()

            if (
                customer_claims.conversation_id != conversation.id
                or customer_claims.organization_id
                != conversation.organization_id
                or customer_claims.connected_system_id
                != conversation.connected_system_id
                or not conversation_customer_id
                or customer_claims.external_customer_id
                != conversation_customer_id
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        "The customer session token does not belong "
                        "to this conversation."
                    ),
                )

            trusted_metadata = dict(
                payload.message_metadata or {}
            )

            for identity_key in (
                "external_customer_id",
                "verified_customer_id",
                "customer_id",
                "owner_id",
                "user_id",
                "sender_id",
                "identity_source",
            ):
                trusted_metadata.pop(
                    identity_key,
                    None,
                )

            trusted_metadata.update(
                {
                    "verified_customer_id": conversation_customer_id,
                    "identity_source": "signed_customer_session",
                }
            )

            payload = payload.model_copy(
                update={
                    "message_metadata": trusted_metadata,
                }
            )

        if payload.sender_type == "owner":
            if current_user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=(
                        "Owner chat messages require authentication."
                    ),
                    headers={
                        "WWW-Authenticate": "Bearer",
                    },
                )

            await require_organization_roles(
                session,
                organization_id=conversation.organization_id,
                current_user=current_user,
                roles=ORGANIZATION_MANAGE_ROLES,
            )

            trusted_metadata = dict(
                payload.message_metadata or {}
            )

            for identity_key in (
                "owner_id",
                "user_id",
                "sender_id",
            ):
                trusted_metadata.pop(
                    identity_key,
                    None,
                )

            trusted_metadata["owner_id"] = str(
                current_user.id
            )
            trusted_metadata[
                "identity_source"
            ] = "authenticated_platform_user"

            payload = payload.model_copy(
                update={
                    "message_metadata": trusted_metadata,
                }
            )

        result = await conversation_chat_service.send_message(
            session,
            conversation_id=conversation_id,
            payload=payload,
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

    except ConversationConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except AgentResponseConflictError as exc:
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

    processing_status = result.agent_run.processing_status

    return ConversationChatResponse(
        conversation_id=conversation_id,
        processing_status=processing_status,
        is_terminal=processing_status
        in {
            "completed",
            "blocked",
            "failed",
        },
        requires_customer_confirmation=(
            processing_status
            == "awaiting_customer_confirmation"
        ),
        requires_owner_approval=(
            processing_status
            == "awaiting_owner_approval"
        ),
        user_message=ConversationMessageRead.model_validate(
            result.user_message
        ),
        assistant_message=(
            ConversationMessageRead.model_validate(
                result.assistant_message
            )
            if result.assistant_message is not None
            else None
        ),
        agent_run=AgentRunRead.model_validate(
            result.agent_run
        ),
    )


@router.post(
    "/conversations/{conversation_id}/messages/",
    response_model=ConversationMessageRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a conversation message",
)
async def create_conversation_message(
    conversation_id: UUID,
    payload: ConversationMessageCreate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConversationMessageRead:
    """Add a message to an active conversation."""

    try:
        await _get_authorized_conversation(
            session,
            conversation_id=conversation_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        message = await conversation_service.create_message(
            session,
            conversation_id=conversation_id,
            payload=payload,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConversationConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return ConversationMessageRead.model_validate(
        message
    )


@router.get(
    "/conversations/{conversation_id}/messages/",
    response_model=list[ConversationMessageRead],
    summary="List conversation messages",
)
async def list_conversation_messages(
    conversation_id: UUID,
    current_user: CurrentUser,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    limit: Annotated[
        int,
        Query(ge=1, le=200),
    ] = 100,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> list[ConversationMessageRead]:
    """Return conversation messages in chronological order."""

    try:
        await _get_authorized_conversation(
            session,
            conversation_id=conversation_id,
            current_user=current_user,
            roles=ORGANIZATION_READ_ROLES,
        )

        messages = await conversation_service.list_messages(
            session,
            conversation_id=conversation_id,
            offset=offset,
            limit=limit,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return [
        ConversationMessageRead.model_validate(message)
        for message in messages
    ]


async def _get_authorized_conversation(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    current_user: CurrentUser,
    roles: set[str],
):
    """Return a conversation after enforcing organization access."""

    conversation = await conversation_service.get(
        session,
        conversation_id,
    )

    await require_organization_roles(
        session,
        organization_id=conversation.organization_id,
        current_user=current_user,
        roles=roles,
    )

    return conversation