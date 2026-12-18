from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shopify_oauth_session import ShopifyOAuthSession


class ShopifyOAuthSessionRepository:
    """Provide database operations for Shopify OAuth sessions."""

    async def create(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        initiated_by_user_id: UUID,
        state_hash: str,
        shop_domain: str,
        requested_scopes: str,
        expires_at: datetime,
    ) -> ShopifyOAuthSession:
        """Create an OAuth session without committing."""

        oauth_session = ShopifyOAuthSession(
            organization_id=organization_id,
            initiated_by_user_id=initiated_by_user_id,
            state_hash=state_hash,
            shop_domain=shop_domain,
            requested_scopes=requested_scopes,
            expires_at=expires_at,
        )

        session.add(oauth_session)
        await session.flush()
        await session.refresh(oauth_session)

        return oauth_session


    async def get_by_state_hash(
        self,
        session: AsyncSession,
        state_hash: str,
    ) -> ShopifyOAuthSession | None:
        """Return an OAuth session by state hash without claiming it."""

        statement = select(ShopifyOAuthSession).where(
            ShopifyOAuthSession.state_hash == state_hash
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_state_hash_for_update(
        self,
        session: AsyncSession,
        state_hash: str,
    ) -> ShopifyOAuthSession | None:
        """Lock and return an OAuth session by state hash."""

        statement = (
            select(ShopifyOAuthSession)
            .where(
                ShopifyOAuthSession.state_hash == state_hash
            )
            .with_for_update()
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_id(
        self,
        session: AsyncSession,
        oauth_session_id: UUID,
    ) -> ShopifyOAuthSession | None:
        """Return an OAuth session by ID."""

        statement = select(ShopifyOAuthSession).where(
            ShopifyOAuthSession.id == oauth_session_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def expire_pending_sessions(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        initiated_by_user_id: UUID,
        shop_domain: str,
    ) -> None:
        """Expire older unused sessions for the same installation."""

        statement = (
            update(ShopifyOAuthSession)
            .where(
                ShopifyOAuthSession.organization_id
                == organization_id,
                ShopifyOAuthSession.initiated_by_user_id
                == initiated_by_user_id,
                ShopifyOAuthSession.shop_domain == shop_domain,
                ShopifyOAuthSession.status == "pending",
            )
            .values(
                status="expired",
                error_message=(
                    "A newer Shopify authorization request "
                    "replaced this session."
                ),
            )
        )

        await session.execute(statement)


shopify_oauth_session_repository = (
    ShopifyOAuthSessionRepository()
)
