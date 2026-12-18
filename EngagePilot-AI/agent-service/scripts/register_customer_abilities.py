"""Idempotently register Django customer abilities in an EXISTING EngagePilot DB.

Usage:
    python -m scripts.register_customer_abilities
    python -m scripts.register_customer_abilities --enable-new

Defaults to policy DISABLED. Use --enable-new only after confirming that the
connected Django store exposes the updated private API. Confirmation gates
remain enforced for high-risk writes. Existing policies are NEVER overwritten.
"""
import argparse
import asyncio

from sqlalchemy import select

from app.capabilities.customer_actions import CUSTOMER_ACTION_SPECS
from app.db.session import AsyncSessionFactory, engine
from app.models.capability_definition import CapabilityDefinition
from app.models.connected_system import ConnectedSystem
from app.models.connection_capability_policy import ConnectionCapabilityPolicy
from app.models.connector_capability import ConnectorCapability
from app.models.connector_definition import ConnectorDefinition


async def register(*, enable_new: bool = False) -> None:
    async with AsyncSessionFactory() as session:
        connector = (await session.execute(
            select(ConnectorDefinition).where(ConnectorDefinition.key == "django-commerce")
        )).scalar_one_or_none()
        if connector is None:
            raise RuntimeError("The django-commerce connector must be registered first.")
        connections = (await session.execute(
            select(ConnectedSystem).where(ConnectedSystem.connector_definition_id == connector.id)
        )).scalars().all()

        created_caps = created_mappings = created_policies = 0
        for spec in CUSTOMER_ACTION_SPECS:
            cap = (await session.execute(
                select(CapabilityDefinition).where(CapabilityDefinition.key == spec.key)
            )).scalar_one_or_none()
            if cap is None:
                cap = CapabilityDefinition(
                    key=spec.key, name=spec.name, description=spec.description,
                    module_key=spec.module_key, action_type=spec.action_type,
                    risk_level=spec.risk_level, default_execution_mode=spec.execution_mode,
                    is_active=True,
                )
                session.add(cap)
                await session.flush()
                created_caps += 1
            mapping = (await session.execute(select(ConnectorCapability).where(
                ConnectorCapability.connector_definition_id == connector.id,
                ConnectorCapability.capability_definition_id == cap.id,
            ))).scalar_one_or_none()
            if mapping is None:
                session.add(ConnectorCapability(
                    connector_definition_id=connector.id,
                    capability_definition_id=cap.id,
                    implementation_key=spec.implementation_key,
                    configuration_schema={}, is_active=True,
                ))
                created_mappings += 1
            for connection in connections:
                policy = (await session.execute(select(ConnectionCapabilityPolicy).where(
                    ConnectionCapabilityPolicy.connected_system_id == connection.id,
                    ConnectionCapabilityPolicy.capability_definition_id == cap.id,
                ))).scalar_one_or_none()
                if policy is None:
                    session.add(ConnectionCapabilityPolicy(
                        connected_system_id=connection.id,
                        capability_definition_id=cap.id,
                        is_enabled=enable_new,
                        execution_mode=spec.execution_mode if enable_new else "disabled",
                        settings={},
                    ))
                    created_policies += 1
        await session.commit()
        print(f"Registered {len(CUSTOMER_ACTION_SPECS)} actions. "
              f"New definitions: {created_caps}; new mappings: {created_mappings}; "
              f"new connection policies: {created_policies}.")
        if not enable_new:
            print("Policies default to disabled. Enable after reviewing them in your owner dashboard.")
        else:
            print("Only newly created policies were enabled. Existing owner settings were preserved.")
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enable-new", action="store_true")
    args = parser.parse_args()
    asyncio.run(register(enable_new=args.enable_new))
