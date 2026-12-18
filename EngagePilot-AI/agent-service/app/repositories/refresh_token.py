from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.refresh_token import RefreshToken


class RefreshTokenRepository:
    """Provide database operations for refresh tokens."""

    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None,
        ip_address: str | None,
    ) -> RefreshToken:
        """Create a refresh-token record without committing."""

        refresh_token = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
        )

        session.add(refresh_token)
        await session.flush()
        await session.refresh(refresh_token)

        return refresh_token

    async def get_by_hash_for_update(
        self,
        session: AsyncSession,
        *,
        token_hash: str,
    ) -> RefreshToken | None:
        """Lock and return a refresh token by hash."""

        statement = (
            select(RefreshToken)
            .where(
                RefreshToken.token_hash == token_hash
            )
            .with_for_update()
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()


refresh_token_repository = RefreshTokenRepository()
