from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.capability_definition import CapabilityDefinition
from app.repositories.capability_definition import (
    capability_definition_repository,
)
from app.schemas.capability_definition import (
    CapabilityDefinitionCreate,
    CapabilityDefinitionListResponse,
    CapabilityDefinitionRead,
    CapabilityDefinitionUpdate,
)


class CapabilityDefinitionNotFoundError(Exception):
    """Raised when a capability definition does not exist."""


class CapabilityDefinitionConflictError(Exception):
    """Raised when a capability key already exists."""


class CapabilityDefinitionService:
    """Handle capability-definition business rules."""

    async def create(
        self,
        session: AsyncSession,
        payload: CapabilityDefinitionCreate,
    ) -> CapabilityDefinition:
        """Create a general platform capability."""

        existing_capability = (
            await capability_definition_repository.get_by_key(
                session,
                payload.key,
            )
        )

        if existing_capability is not None:
            raise CapabilityDefinitionConflictError(
                "A capability with this key already exists."
            )

        try:
            capability = (
                await capability_definition_repository.create(
                    session,
                    key=payload.key,
                    name=payload.name,
                    description=payload.description,
                    module_key=payload.module_key,
                    action_type=payload.action_type,
                    risk_level=payload.risk_level,
                    default_execution_mode=(
                        payload.default_execution_mode
                    ),
                )
            )

            await session.commit()
            await session.refresh(capability)

            return capability

        except IntegrityError as exc:
            await session.rollback()

            raise CapabilityDefinitionConflictError(
                "A capability with this key already exists."
            ) from exc

    async def get(
        self,
        session: AsyncSession,
        capability_id: UUID,
    ) -> CapabilityDefinition:
        """Return a capability definition or raise an error."""

        capability = (
            await capability_definition_repository.get_by_id(
                session,
                capability_id,
            )
        )

        if capability is None:
            raise CapabilityDefinitionNotFoundError(
                "Capability definition was not found."
            )

        return capability

    async def list(
        self,
        session: AsyncSession,
        *,
        limit: int,
        offset: int,
        active_only: bool,
        module_key: str | None,
        action_type: str | None,
        risk_level: str | None,
        search: str | None,
    ) -> CapabilityDefinitionListResponse:
        """Return filtered capability definitions."""

        normalized_module_key = (
            module_key.strip().lower()
            if module_key is not None
            else None
        )

        normalized_search = (
            search.strip()
            if search is not None and search.strip()
            else None
        )

        capabilities = (
            await capability_definition_repository.list(
                session,
                limit=limit,
                offset=offset,
                active_only=active_only,
                module_key=normalized_module_key,
                action_type=action_type,
                risk_level=risk_level,
                search=normalized_search,
            )
        )

        total = await capability_definition_repository.count(
            session,
            active_only=active_only,
            module_key=normalized_module_key,
            action_type=action_type,
            risk_level=risk_level,
            search=normalized_search,
        )

        return CapabilityDefinitionListResponse(
            items=[
                CapabilityDefinitionRead.model_validate(
                    capability
                )
                for capability in capabilities
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def update(
        self,
        session: AsyncSession,
        capability_id: UUID,
        payload: CapabilityDefinitionUpdate,
    ) -> CapabilityDefinition:
        """Partially update a capability definition."""

        capability = await self.get(
            session,
            capability_id,
        )

        update_data = payload.model_dump(
            exclude_unset=True,
        )

        for field_name, field_value in update_data.items():
            if field_name == "description":
                setattr(
                    capability,
                    field_name,
                    field_value,
                )
                continue

            if field_value is not None:
                setattr(
                    capability,
                    field_name,
                    field_value,
                )

        try:
            await session.commit()
            await session.refresh(capability)

            return capability

        except IntegrityError as exc:
            await session.rollback()

            raise CapabilityDefinitionConflictError(
                "Capability update could not be completed."
            ) from exc


capability_definition_service = CapabilityDefinitionService()