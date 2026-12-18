from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation


class ConversationRepository:
    """Provide database operations for conversations."""

    async def create(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID,
        external_customer_id: str | None,
        title: str | None,
        channel: str,
        preferred_language: str,
        conversation_metadata: dict,
    ) -> Conversation:
        """Create a conversation without committing."""

        conversation = Conversation(
            organization_id=organization_id,
            connected_system_id=connected_system_id,
            external_customer_id=external_customer_id,
            title=title,
            channel=channel,
            preferred_language=preferred_language,
            conversation_metadata=conversation_metadata,
        )

        session.add(conversation)

        await session.flush()
        await session.refresh(conversation)

        return conversation

    async def get_by_id(
        self,
        session: AsyncSession,
        conversation_id: UUID,
    ) -> Conversation | None:
        """Return one conversation by UUID."""

        statement = select(Conversation).where(
            Conversation.id == conversation_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def list_by_organization(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        status: str | None,
        offset: int,
        limit: int,
    ) -> list[Conversation]:
        """Return conversations belonging to an organization."""

        statement = select(Conversation).where(
            Conversation.organization_id == organization_id
        )

        if status is not None:
            statement = statement.where(
                Conversation.status == status
            )

        statement = (
            statement
            .order_by(
                Conversation.last_message_at.desc(),
                Conversation.created_at.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        result = await session.execute(statement)

        return list(result.scalars().all())


conversation_repository = ConversationRepository()