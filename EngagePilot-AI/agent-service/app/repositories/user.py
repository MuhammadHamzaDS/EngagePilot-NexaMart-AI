from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    """Provide database operations for users."""

    async def create(
        self,
        session: AsyncSession,
        *,
        email: str,
        full_name: str,
        password_hash: str,
    ) -> User:
        """Create a user without committing."""

        user = User(
            email=email,
            full_name=full_name,
            password_hash=password_hash,
        )

        session.add(user)
        await session.flush()
        await session.refresh(user)

        return user

    async def get_by_id(
        self,
        session: AsyncSession,
        user_id: UUID,
    ) -> User | None:
        """Return a user by UUID."""

        result = await session.execute(
            select(User).where(User.id == user_id)
        )

        return result.scalar_one_or_none()

    async def get_by_email(
        self,
        session: AsyncSession,
        email: str,
    ) -> User | None:
        """Return a user by normalized email."""

        result = await session.execute(
            select(User).where(User.email == email)
        )

        return result.scalar_one_or_none()


user_repository = UserRepository()
