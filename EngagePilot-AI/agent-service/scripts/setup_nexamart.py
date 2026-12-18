"""One-time / repeatable LOCAL setup of EngagePilot + NexaMart.

Run from agent-service directory after configuring PostgreSQL and migrations:
    python -m scripts.setup_nexamart

This is a local trusted-administrator operation: it uses the existing DB session,
never exposes or bypasses an HTTP authentication endpoint, and requires the
existing owner's password if the organization already has an owner.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import re
import secrets
import shutil
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select

AGENT_SERVICE = Path(__file__).resolve().parents[1]
WORKSPACE = Path(__file__).resolve().parents[3]


def read_env_file(path: Path) -> dict[str, str]:
    """Read simple KEY=value environment files without printing secrets."""
    if not path.exists():
        return {}
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
        if match:
            value = match.group(2).strip()
            if value and value[0] in "\"'" and value[-1] == value[0]:
                value = value[1:-1]
            result[match.group(1)] = value
    return result


def update_env_file(path: Path, values: dict[str, str]) -> None:
    """Modify only selected keys and preserve the user's existing settings."""
    if path.exists():
        original = path.read_text(encoding="utf-8-sig")
    elif path.with_name('.env.example').exists():
        original = path.with_name('.env.example').read_text(encoding="utf-8-sig")
    else:
        original = ''

    for key, value in values.items():
        if '\n' in value or '\r' in value:
            raise ValueError(f"Unsafe newline in {key}")
        regex = re.compile(rf"(?m)^{re.escape(key)}\s*=.*$")
        line = f"{key}={value}"
        if regex.search(original):
            original = regex.sub(lambda _: line, original)
        else:
            original = original.rstrip('\n') + f"\n{line}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(original.rstrip('\n') + '\n', encoding='utf-8')
    if os.name != 'nt':
        os.chmod(path, 0o600)


def prompt_owner() -> tuple[str, str, str]:
    email = input('EngagePilot owner email: ').strip().lower()
    if not email or '@' not in email:
        raise ValueError('Enter a valid owner email address.')
    name = input('Owner full name (for a new account): ').strip() or 'NexaMart Owner'
    password = getpass('EngagePilot owner password: ')
    if not password:
        raise ValueError('Owner password is required.')
    return email, name, password


CORE_ABILITIES = (
    # key, description, type, risk, execution mode
    ('products.search', 'Find NexaMart products', 'read', 'low', 'direct'),
    ('inventory.check', 'Check NexaMart product stock', 'read', 'low', 'direct'),
    ('cart.add_item', 'Add to the verified customer cart', 'write', 'medium', 'direct'),
    ('cart.get', 'Read the verified customer cart', 'read', 'low', 'direct'),
    ('cart.remove_item', 'Remove an owned cart item', 'write', 'medium', 'direct'),
    ('cart.update_quantity', 'Change quantity of an owned cart item', 'write', 'medium', 'direct'),
    ('cart.clear', 'Clear the verified customer cart', 'write', 'high', 'customer_confirmation'),
    ('orders.list', 'List the verified customer orders', 'read', 'low', 'direct'),
    ('orders.cancel', 'Cancel an eligible owned order', 'write', 'high', 'customer_confirmation'),
    ('checkout.prepare', 'Prepare a secure checkout handoff', 'write', 'high', 'customer_confirmation'),
    ('inventory.update', 'Owner-approved stock change', 'write', 'high', 'owner_approval'),
)


async def configure_database(email: str, name: str, password: str, *, store_url: str,
                             store_identifier: str, api_token: str) -> tuple[str, str]:
    # Imports delayed until after local environment settings are resolved.
    from anyio import to_thread
    from app.auth.security import hash_password, verify_password
    from app.capabilities.customer_actions import CUSTOMER_ACTION_SPECS
    from app.db.session import AsyncSessionFactory, engine
    from app.models.capability_definition import CapabilityDefinition
    from app.models.connected_system import ConnectedSystem
    from app.models.connection_capability_policy import ConnectionCapabilityPolicy
    from app.models.connector_capability import ConnectorCapability
    from app.models.connector_definition import ConnectorDefinition
    from app.models.organization_membership import OrganizationMembership
    from app.repositories.organization import organization_repository
    from app.repositories.organization_membership import organization_membership_repository
    from app.repositories.user import user_repository
    from app.schemas.connection_credential import ConnectionCredentialUpsert
    from app.services.connection_credential import connection_credential_service

    try:
        async with AsyncSessionFactory() as session:
            organization = await organization_repository.get_by_slug(session, 'nexamart')
            if organization is None:
                organization = await organization_repository.create(
                    session, name='NexaMart', slug='nexamart')
                print('Created NexaMart organization.')

            # Never silently elevate a different user in an already-owned org.
            owners = (await session.execute(select(OrganizationMembership).where(
                OrganizationMembership.organization_id == organization.id,
                OrganizationMembership.role == 'owner',
                OrganizationMembership.is_active.is_(True),
            ))).scalars().all()

            user = await user_repository.get_by_email(session, email)
            if owners and (user is None or all(owner.user_id != user.id for owner in owners)):
                raise PermissionError(
                    'NexaMart already has another owner. Log in as its current owner; '
                    'this setup will not transfer ownership.')

            if user is not None:
                if not user.is_active or not await to_thread.run_sync(
                    verify_password, password, user.password_hash):
                    raise PermissionError('Existing owner account/password is incorrect.')
            else:
                if len(password) < 10:
                    raise ValueError('New owner password must be at least 10 characters.')
                password2 = getpass('Confirm new owner password: ')
                if password != password2:
                    raise ValueError('Password confirmation did not match.')
                user = await user_repository.create(
                    session, email=email, full_name=name,
                    password_hash=await to_thread.run_sync(hash_password, password))

            membership = await organization_membership_repository.get_by_organization_and_user(
                session, organization_id=organization.id, user_id=user.id)
            if membership is None:
                await organization_membership_repository.create(
                    session, organization_id=organization.id, user_id=user.id, role='owner')
            elif not owners:
                membership.role, membership.is_active = 'owner', True

            connector = (await session.execute(select(ConnectorDefinition).where(
                ConnectorDefinition.key == 'django-commerce'))).scalar_one_or_none()
            if connector is None:
                connector = ConnectorDefinition(
                    key='django-commerce', name='NexaMart Django Commerce',
                    description='Trusted NexaMart Django ecommerce integration',
                    connector_type='native', version='1.0.0', is_active=True)
                session.add(connector)
                await session.flush()

            connections = (await session.execute(select(ConnectedSystem).where(
                ConnectedSystem.organization_id == organization.id,
                ConnectedSystem.connector_definition_id == connector.id,
            ))).scalars().all()
            connection = next((c for c in connections
                               if c.external_identifier == store_identifier), None)
            if connection is None and len(connections) == 1:
                connection = connections[0]
            if connection is None and connections:
                raise RuntimeError('Multiple Django connections: choose a connection manually.')
            if connection is None:
                connection = ConnectedSystem(
                    organization_id=organization.id, connector_definition_id=connector.id,
                    name='NexaMart Store', external_identifier=store_identifier,
                    base_url=store_url, status='pending', is_active=True, settings={})
                session.add(connection)
                await session.flush()
            else:
                connection.base_url = store_url
                connection.is_active = True

            # Explicit, exact browser origins, not a production wildcard.
            existing_settings = dict(connection.settings or {})
            widget = dict(existing_settings.get('widget') or {})
            widget.setdefault('enabled', True)
            widget.setdefault('brand_name', 'NexaMart AI')
            widget.setdefault('welcome_message', 'How can I help you with NexaMart?')
            widget['allowed_origins'] = ['http://localhost:5173', 'http://127.0.0.1:5173']
            existing_settings['widget'] = widget
            connection.settings = existing_settings

            # First save the identity and definitions together.
            await session.commit()
            await connection_credential_service.upsert(
                session, connection_id=connection.id,
                payload=ConnectionCredentialUpsert(
                    credential_type='api_token', credentials={'api_token': api_token}))

            specifications = []
            for key, description, action_type, risk_level, execution_mode in CORE_ABILITIES:
                specifications.append((key, key.replace('.', ' ').replace('_', ' ').title(),
                                       description, action_type, risk_level, execution_mode,
                                       f'commerce.{key}'))
            for spec in CUSTOMER_ACTION_SPECS:
                specifications.append((spec.key, spec.name, spec.description,
                                       spec.action_type, spec.risk_level,
                                       spec.execution_mode, spec.implementation_key))

            enabled_count = 0
            for key, title, description, action_type, risk_level, mode, implementation_key in specifications:
                cap = (await session.execute(select(CapabilityDefinition).where(
                    CapabilityDefinition.key == key))).scalar_one_or_none()
                if cap is None:
                    cap = CapabilityDefinition(
                        key=key, name=title, description=description,
                        module_key=key.split('.')[0], action_type=action_type,
                        risk_level=risk_level, default_execution_mode=mode,
                        is_active=True)
                    session.add(cap)
                    await session.flush()
                mapping = (await session.execute(select(ConnectorCapability).where(
                    ConnectorCapability.connector_definition_id == connector.id,
                    ConnectorCapability.capability_definition_id == cap.id,
                ))).scalar_one_or_none()
                if mapping is None:
                    session.add(ConnectorCapability(
                        connector_definition_id=connector.id,
                        capability_definition_id=cap.id,
                        implementation_key=implementation_key,
                        configuration_schema={}, is_active=True))

                policy = (await session.execute(select(ConnectionCapabilityPolicy).where(
                    ConnectionCapabilityPolicy.connected_system_id == connection.id,
                    ConnectionCapabilityPolicy.capability_definition_id == cap.id,
                ))).scalar_one_or_none()
                # Inventory changes stay disabled until an owner explicitly approves.
                if key == 'inventory.update':
                    target_enabled, target_mode = False, 'disabled'
                else:
                    target_enabled, target_mode = True, mode
                if policy is None:
                    session.add(ConnectionCapabilityPolicy(
                        connected_system_id=connection.id,
                        capability_definition_id=cap.id,
                        is_enabled=target_enabled, execution_mode=target_mode,
                        settings={}))
                    if target_enabled:
                        enabled_count += 1
                elif policy.execution_mode == 'disabled' and not policy.is_enabled and target_enabled:
                    # Local owner explicitly invoked setup; enable previously
                    # disabled defaults, preserving all other custom policies.
                    policy.is_enabled = True
                    policy.execution_mode = target_mode
                    enabled_count += 1

            await session.commit()
            print(f'Configured {len(specifications)} capabilities ({enabled_count} newly enabled).')
            return str(organization.id), str(connection.id)
    finally:
        await engine.dispose()


async def verify_connection(connection_id: str) -> bool:
    from uuid import UUID
    from app.db.session import AsyncSessionFactory, engine
    from app.services.connection_verification import connection_verification_service
    try:
        async with AsyncSessionFactory() as session:
            result = await connection_verification_service.verify(
                session, connection_id=UUID(connection_id))
            print(f'NexaMart connection verification: {result.verification_status}')
            if result.verification_status != 'verified':
                print('Django backend message:', result.message)
            return result.verification_status == 'verified'
    except Exception as exc:
        print(f'Connection verification not completed: {exc.__class__.__name__}: {exc}')
        return False
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', type=Path, default=WORKSPACE / 'ecommerce-web' / 'backend')
    parser.add_argument('--store-url', default='http://127.0.0.1:8001')
    parser.add_argument('--agent-url', default='http://127.0.0.1:8000')
    parser.add_argument('--skip-verify', action='store_true', help='Use when Django is not running yet')
    args = parser.parse_args()
    for address in (args.store_url, args.agent_url):
        parsed = urlsplit(address)
        if parsed.scheme != 'http' or parsed.hostname not in ('localhost', '127.0.0.1', '::1'):
            raise SystemExit('This setup intentionally supports loopback HTTP only.')
    backend = args.backend.resolve()
    if not (backend / 'manage.py').exists():
        raise SystemExit('NexaMart backend not found. Use --backend PATH_TO_ECOMMERCE_WEB_BACKEND')
    if not (AGENT_SERVICE / '.env').exists():
        raise SystemExit('First configure agent-service/.env database URL and encryption/JWT keys.')

    # These flags are ONLY for development loopback connectors. Restart FastAPI
    # after setup for it to read the adjusted .env.
    update_env_file(AGENT_SERVICE / '.env', {
        'APP_ENV': 'development', 'DEBUG': 'true',
        'ALLOW_PRIVATE_CONNECTOR_HOSTS': 'true',
        'ALLOW_INSECURE_CONNECTOR_HTTP': 'true',
        'WIDGET_CORS_ALLOWED_ORIGINS': '["http://localhost:5173","http://127.0.0.1:5173"]',
        'CORS_ALLOWED_ORIGINS': '["http://localhost:5173","http://127.0.0.1:5173","http://localhost:5174","http://127.0.0.1:5174"]',
    })
    backend_env_path = backend / '.env'
    django_env = read_env_file(backend_env_path)
    token = django_env.get('ENGAGEPILOT_API_TOKEN') or secrets.token_urlsafe(48)
    identifier = django_env.get('ENGAGEPILOT_STORE_IDENTIFIER') or 'django-commerce-store'

    email, name, password = prompt_owner()
    try:
        org_id, conn_id = asyncio.run(configure_database(
            email, name, password, store_url=args.store_url.rstrip('/'),
            store_identifier=identifier, api_token=token))
    except Exception as exc:
        raise SystemExit(f'Setup stopped (no credentials were printed): {exc}') from exc

    update_env_file(backend_env_path, {
        'ENGAGEPILOT_API_TOKEN': token,
        'ENGAGEPILOT_CONNECTION_ID': conn_id,
        'ENGAGEPILOT_AGENT_SERVICE_URL': args.agent_url.rstrip('/'),
        'ENGAGEPILOT_STORE_IDENTIFIER': identifier,
    })
    frontend = backend.parent / 'frontend'
    update_env_file(frontend / '.env.local', {
        'VITE_API_BASE_URL': f'{args.store_url.rstrip("/")}/api',
        'VITE_ENGAGEPILOT_CONNECTION_ID': conn_id,
        'VITE_ENGAGEPILOT_AGENT_URL': args.agent_url.rstrip('/'),
        'VITE_ENGAGEPILOT_STORE_URL': args.store_url.rstrip('/'),
    })
    update_env_file(AGENT_SERVICE.parent / 'owner-dashboard' / '.env.local', {
        'VITE_API_BASE_URL': f'{args.agent_url.rstrip("/")}/api/v1',
        'VITE_DEFAULT_ORGANIZATION_ID': org_id,
    })
    widget_dist = AGENT_SERVICE.parent / 'customer-widget' / 'dist' / 'engagepilot-widget.js'
    if widget_dist.exists():
        (frontend / 'public').mkdir(exist_ok=True, parents=True)
        shutil.copy2(widget_dist, frontend / 'public' / 'engagepilot-widget.js')
    else:
        print('WARNING: compiled widget missing; frontend/public asset must be copied manually.')

    print('Organization ID:', org_id)
    print('Connection ID:', conn_id)
    print('Backend/frontend .env updated. API token was kept private.')
    print('Restart Django, FastAPI and Vite after setup.')
    if not args.skip_verify:
        print('Attempting verification (Django must already be running/restarted)...')
        asyncio.run(verify_connection(conn_id))
    print('Sign into owner dashboard with:', email)


if __name__ == '__main__':
    main()
