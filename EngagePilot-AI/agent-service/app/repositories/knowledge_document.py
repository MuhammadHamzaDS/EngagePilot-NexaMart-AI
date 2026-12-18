from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_document import KnowledgeDocument


class KnowledgeDocumentRepository:
    """Provide database operations for knowledge documents."""

    async def create(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID | None,
        title: str,
        source_type: str,
        content_type: str,
        language_code: str,
        raw_text: str,
        checksum: str,
        document_metadata: dict,
        original_filename: str | None = None,
        source_uri: str | None = None,
    ) -> KnowledgeDocument:
        """Create a pending document without committing."""

        document = KnowledgeDocument(
            organization_id=organization_id,
            connected_system_id=connected_system_id,
            title=title,
            source_type=source_type,
            status="pending",
            content_type=content_type,
            original_filename=original_filename,
            source_uri=source_uri,
            language_code=language_code,
            raw_text=raw_text,
            checksum=checksum,
            chunk_count=0,
            document_metadata=document_metadata,
        )

        session.add(document)

        await session.flush()
        await session.refresh(document)

        return document

    async def get_by_id(
        self,
        session: AsyncSession,
        document_id: UUID,
    ) -> KnowledgeDocument | None:
        """Return one document by UUID."""

        statement = select(
            KnowledgeDocument
        ).where(
            KnowledgeDocument.id == document_id
        )

        result = await session.execute(
            statement
        )

        return result.scalar_one_or_none()

    async def list_by_organization(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID | None,
        document_status: str | None,
        include_archived: bool,
        offset: int,
        limit: int,
    ) -> list[KnowledgeDocument]:
        """Return knowledge documents for an organization."""

        statement = select(
            KnowledgeDocument
        ).where(
            KnowledgeDocument.organization_id
            == organization_id
        )

        if connected_system_id is not None:
            statement = statement.where(
                KnowledgeDocument.connected_system_id
                == connected_system_id
            )

        if document_status is not None:
            statement = statement.where(
                KnowledgeDocument.status
                == document_status
            )

        if not include_archived:
            statement = statement.where(
                KnowledgeDocument.status != "archived",
                KnowledgeDocument.is_active.is_(True),
            )

        statement = (
            statement
            .order_by(
                KnowledgeDocument.created_at.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        result = await session.execute(
            statement
        )

        return list(
            result.scalars().all()
        )


knowledge_document_repository = (
    KnowledgeDocumentRepository()
)
