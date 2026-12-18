from app.api.v1.endpoints.whatsapp_recovery import router as whatsapp_recovery_router

from fastapi import APIRouter

from app.api.v1.endpoints.agent_runs import (
    router as agent_runs_router,
)
from app.api.v1.endpoints.auth import (
    router as auth_router,
)
from app.api.v1.endpoints.capability_access import (
    router as capability_access_router,
)
from app.api.v1.endpoints.capability_definitions import (
    router as capability_definitions_router,
)
from app.api.v1.endpoints.capability_executions import (
    router as capability_executions_router,
)
from app.api.v1.endpoints.connected_systems import (
    router as connected_systems_router,
)
from app.api.v1.endpoints.connection_capability_policies import (
    router as connection_capability_policies_router,
)
from app.api.v1.endpoints.connection_credentials import (
    router as connection_credentials_router,
)
from app.api.v1.endpoints.connection_verification import (
    router as connection_verification_router,
)
from app.api.v1.endpoints.connector_capabilities import (
    router as connector_capabilities_router,
)
from app.api.v1.endpoints.connector_definitions import (
    router as connector_definitions_router,
)
from app.api.v1.endpoints.conversations import (
    router as conversations_router,
)
from app.api.v1.endpoints.health import (
    router as health_router,
)
from app.api.v1.endpoints.knowledge import (
    router as knowledge_router,
)
from app.api.v1.endpoints.organization_memberships import (
    router as organization_memberships_router,
)
from app.api.v1.endpoints.organizations import (
    router as organizations_router,
)
from app.api.v1.endpoints.shopify_oauth import (
    router as shopify_oauth_router,
)
from app.api.v1.endpoints.widget import (
    router as widget_router,
)
from app.api.v1.endpoints import whatsapp_webhook


api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(organizations_router)
api_router.include_router(organization_memberships_router)
api_router.include_router(shopify_oauth_router)
api_router.include_router(connector_definitions_router)
api_router.include_router(connected_systems_router)
api_router.include_router(capability_definitions_router)
api_router.include_router(connector_capabilities_router)
api_router.include_router(connection_capability_policies_router)
api_router.include_router(connection_credentials_router)
api_router.include_router(connection_verification_router)
api_router.include_router(capability_access_router)
api_router.include_router(capability_executions_router)
api_router.include_router(conversations_router)
api_router.include_router(agent_runs_router)
api_router.include_router(knowledge_router)
api_router.include_router(widget_router)

# WhatsApp Cloud API webhook
api_router.include_router(whatsapp_webhook.router)
api_router.include_router(whatsapp_recovery_router)
