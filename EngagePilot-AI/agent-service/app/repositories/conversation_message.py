from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation_message import ConversationMessage


class ConversationMessageRepository:
    """Provide database operations for conversation messages."""

    async def create(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        sender_type: str,
        message_type: str,
        content: str,
        language_code: str | None,
        normalized_text: str | None,
        message_metadata: dict,
    ) -> ConversationMessage:
        """Create a conversation message without committing."""

        message = ConversationMessage(
            conversation_id=conversation_id,
            sender_type=sender_type,
            message_type=message_type,
            content=content,
            language_code=language_code,
            normalized_text=normalized_text,
            message_metadata=message_metadata,
        )

        session.add(message)

        await session.flush()
        await session.refresh(message)

        return message

    async def get_by_id(
        self,
        session: AsyncSession,
        message_id: UUID,
    ) -> ConversationMessage | None:
        """Return one conversation message by UUID."""

        statement = select(
            ConversationMessage
        ).where(
            ConversationMessage.id == message_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def list_by_conversation(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        offset: int,
        limit: int,
    ) -> list[ConversationMessage]:
        """Return messages in chronological order."""

        statement = (
            select(ConversationMessage)
            .where(
                ConversationMessage.conversation_id
                == conversation_id
            )
            .order_by(
                ConversationMessage.created_at.asc(),
                ConversationMessage.id.asc(),
            )
            .offset(offset)
            .limit(limit)
        )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def list_recent_by_conversation(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        limit: int,
    ) -> list[ConversationMessage]:
        """Return recent messages in chronological order."""

        statement = (
            select(ConversationMessage)
            .where(
                ConversationMessage.conversation_id
                == conversation_id
            )
            .order_by(
                ConversationMessage.created_at.desc(),
                ConversationMessage.id.desc(),
            )
            .limit(limit)
        )

        result = await session.execute(statement)

        messages = list(
            result.scalars().all()
        )

        messages.reverse()

        return messages


conversation_message_repository = (
    ConversationMessageRepository()
)