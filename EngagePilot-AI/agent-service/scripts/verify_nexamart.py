"""Check the existing NexaMart connection without exposing secrets."""
import asyncio
from sqlalchemy import select
from app.db.session import AsyncSessionFactory, engine
from app.models.connected_system import ConnectedSystem
from app.models.connector_definition import ConnectorDefinition
from app.models.organization import Organization
from app.services.connection_verification import connection_verification_service


async def main() -> int:
    try:
        async with AsyncSessionFactory() as session:
            stmt = (
                select(ConnectedSystem)
                .join(Organization, ConnectedSystem.organization_id == Organization.id)
                .join(ConnectorDefinition, ConnectedSystem.connector_definition_id == ConnectorDefinition.id)
                .where(Organization.slug == 'nexamart', ConnectorDefinition.key == 'django-commerce')
            )
            connections = (await session.execute(stmt)).scalars().all()
            if not connections:
                print('No NexaMart Django connection. Run setup_nexamart first.')
                return 1
            if len(connections) > 1:
                print('Multiple NexaMart Django connections. Select one manually.')
                return 1
            result = await connection_verification_service.verify(
                session, connection_id=connections[0].id)
            print(f'Connection {connections[0].id}: {result.verification_status}')
            print(result.message)
            return 0 if result.verification_status == 'verified' else 1
    finally:
        await engine.dispose()


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))
