from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ShopifyOAuthAuthorizeRequest(BaseModel):
    """Start a Shopify installation for one organization."""

    organization_id: UUID

    shop_domain: str = Field(
        min_length=3,
        max_length=500,
    )

    @field_validator("shop_domain")
    @classmethod
    def normalize_input(cls, value: str) -> str:
        """Trim the merchant-supplied shop value."""

        return value.strip()


class ShopifyOAuthAuthorizeResponse(BaseModel):
    """Authorization URL returned to the owner dashboard."""

    authorization_url: str
    launch_url: str
    shop_domain: str
    expires_at: datetime


class ShopifyOAuthCallbackResult(BaseModel):
    """Internal result produced after a successful callback."""

    connection_id: UUID
    organization_id: UUID
    shop_domain: str
    shop_name: str
