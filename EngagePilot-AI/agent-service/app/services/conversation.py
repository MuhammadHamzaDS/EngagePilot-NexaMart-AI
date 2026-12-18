from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.conversation_message import ConversationMessage
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.conversation import (
    conversation_repository,
)
from app.repositories.conversation_message import (
    conversation_message_repository,
)
from app.repositories.organization import (
    organization_repository,
)
from app.schemas.conversation import (
    ConversationCreate,
    ConversationMessageCreate,
    ConversationUpdate,
)


class ConversationNotFoundError(Exception):
    """Raised when a conversation does not exist."""


class ConversationOrganizationNotFoundError(Exception):
    """Raised when the organization does not exist."""


class ConversationConnectionNotFoundError(Exception):
    """Raised when the connected system does not exist."""


class ConversationValidationError(Exception):
    """Raised when conversation data is invalid."""


class ConversationConflictError(Exception):
    """Raised when an operation conflicts with conversation state."""


class ConversationService:
    """Create and manage conversations and messages."""

    async def create(
        self,
        session: AsyncSession,
        payload: ConversationCreate,
    ) -> Conversation:
        """Create a conversation for a connected system."""

        organization = await organization_repository.get_by_id(
            session,
            payload.organization_id,
        )

        if organization is None:
            raise ConversationOrganizationNotFoundError(
                "Organization was not found."
            )

        connection = await connected_system_repository.get_by_id(
            session,
            payload.connected_system_id,
        )

        if connection is None:
            raise ConversationConnectionNotFoundError(
                "Connected system was not found."
            )

        if connection.organization_id != organization.id:
            raise ConversationValidationError(
                "The connected system does not belong "
                "to the selected organization."
            )

        if not connection.is_active:
            raise ConversationValidationError(
                "A conversation cannot use a disabled connection."
            )

        conversation = await conversation_repository.create(
            session,
            organization_id=organization.id,
            connected_system_id=connection.id,
            external_customer_id=(
                payload.external_customer_id
            ),
            title=payload.title,
            channel=payload.channel,
            preferred_language=payload.preferred_language,
            conversation_metadata=(
                payload.conversation_metadata
            ),
        )

        await session.commit()
        await session.refresh(conversation)

        return conversation

    async def get(
        self,
        session: AsyncSession,
        conversation_id: UUID,
    ) -> Conversation:
        """Return a conversation or raise an error."""

        conversation = await conversation_repository.get_by_id(
            session,
            conversation_id,
        )

        if conversation is None:
            raise ConversationNotFoundError(
                "Conversation was not found."
            )

        return conversation

    async def list_by_organization(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        status: str | None,
        offset: int,
        limit: int,
    ) -> list[Conversation]:
        """Return organization conversations."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise ConversationOrganizationNotFoundError(
                "Organization was not found."
            )

        return await conversation_repository.list_by_organization(
            session,
            organization_id=organization_id,
            status=status,
            offset=offset,
            limit=limit,
        )

    async def update(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        payload: ConversationUpdate,
    ) -> Conversation:
        """Update conversation settings or status."""

        conversation = await self.get(
            session,
            conversation_id,
        )

        update_data = payload.model_dump(
            exclude_unset=True
        )

        for field_name, field_value in update_data.items():
            setattr(
                conversation,
                field_name,
                field_value,
            )

        await session.commit()
        await session.refresh(conversation)

        return conversation

    async def create_message(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        payload: ConversationMessageCreate,
    ) -> ConversationMessage:
        """Create a message inside an active conversation."""

        conversation = await self.get(
            session,
            conversation_id,
        )

        if conversation.status != "active":
            raise ConversationConflictError(
                "Messages can only be added "
                "to active conversations."
            )

        message = await conversation_message_repository.create(
            session,
            conversation_id=conversation.id,
            sender_type=payload.sender_type,
            message_type=payload.message_type,
            content=payload.content,
            language_code=payload.language_code,
            normalized_text=None,
            message_metadata=payload.message_metadata,
        )

        conversation.last_message_at = datetime.now(UTC)

        await session.commit()
        await session.refresh(message)

        return message

    async def list_messages(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        offset: int,
        limit: int,
    ) -> list[ConversationMessage]:
        """Return messages belonging to a conversation."""

        await self.get(
            session,
            conversation_id,
        )

        return (
            await conversation_message_repository
            .list_by_conversation(
                session,
                conversation_id=conversation_id,
                offset=offset,
                limit=limit,
            )
        )


conversation_service = ConversationService()