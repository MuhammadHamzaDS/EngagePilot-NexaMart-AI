import argparse
import asyncio
from getpass import getpass
from uuid import UUID

from anyio import to_thread

from app.auth.security import hash_password, verify_password
from app.db.session import AsyncSessionFactory
from app.repositories.organization import (
    organization_repository,
)
from app.repositories.organization_membership import (
    organization_membership_repository,
)
from app.repositories.user import user_repository


async def bootstrap_owner(
    *,
    organization_id: UUID,
) -> None:
    """Create or attach the first owner for an existing organization."""

    email = input("Owner email: ").strip().lower()
    full_name = " ".join(
        input("Owner full name: ").split()
    )

    password = getpass(
        "Owner password (minimum 10 characters): "
    )
    password_confirmation = getpass(
        "Confirm owner password: "
    )

    if len(password) < 10:
        raise ValueError(
            "Password must contain at least 10 characters."
        )

    if password != password_confirmation:
        raise ValueError(
            "Password confirmation does not match."
        )

    async with AsyncSessionFactory() as session:
        organization = (
            await organization_repository.get_by_id(
                session,
                organization_id,
            )
        )

        if organization is None:
            raise ValueError(
                "Organization was not found."
            )

        owner_count = await organization_membership_repository.count_active_owners(
            session,
            organization_id=organization.id,
        )
        user = await user_repository.get_by_email(
            session,
            email,
        )
        # This command is ONLY for recovering an ownerless organization.
        # Never silently transfer control of an already-owned organization.
        if owner_count:
            raise PermissionError(
                "This organization already has an owner; use the authenticated "
                "membership management API instead."
            )
        if user is not None:
            if not user.is_active or not await to_thread.run_sync(
                verify_password, password, user.password_hash,
            ):
                raise PermissionError("Existing user credentials were not verified.")

        if user is None:
            password_hash = await to_thread.run_sync(
                hash_password,
                password,
            )

            user = await user_repository.create(
                session,
                email=email,
                full_name=full_name,
                password_hash=password_hash,
            )

        membership = (
            await organization_membership_repository
            .get_by_organization_and_user(
                session,
                organization_id=organization.id,
                user_id=user.id,
            )
        )

        if membership is None:
            membership = (
                await organization_membership_repository
                .create(
                    session,
                    organization_id=organization.id,
                    user_id=user.id,
                    role="owner",
                )
            )
        else:
            membership.role = "owner"
            membership.is_active = True

        await session.commit()

        print(
            "Owner ready:",
            user.email,
            "->",
            organization.name,
        )


def main() -> None:
    """Parse arguments and run the owner bootstrap command."""

    parser = argparse.ArgumentParser(
        description=(
            "Create or attach an owner to an existing organization."
        )
    )

    parser.add_argument(
        "--organization-id",
        required=True,
        type=UUID,
    )

    args = parser.parse_args()

    asyncio.run(
        bootstrap_owner(
            organization_id=args.organization_id,
        )
    )


if __name__ == "__main__":
    main()
