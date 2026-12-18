import logging
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.connectors.shopify_oauth import (
    ShopifyOAuthConfigurationError,
    ShopifyOAuthValidationError,
)
from app.core.config import settings
from app.db.session import get_database_session
from app.schemas.shopify_oauth import (
    ShopifyOAuthAuthorizeRequest,
    ShopifyOAuthAuthorizeResponse,
)
from app.services.shopify_oauth import (
    ShopifyOAuthConflictError,
    ShopifyOAuthPermissionError,
    ShopifyOAuthProcessingError,
    shopify_oauth_service,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/connectors/shopify",
    tags=["Shopify OAuth"],
)


def _result_redirect(
    *,
    status_value: str,
    connection_id: str | None = None,
    shop_domain: str | None = None,
    error_code: str | None = None,
) -> RedirectResponse:
    """Build a redirect to the configured owner-dashboard result page."""

    result_url = settings.shopify_oauth_result_url.strip()
    parsed_url = urlparse(result_url)

    if (
        parsed_url.scheme not in {"http", "https"}
        or not parsed_url.netloc
    ):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SHOPIFY_OAUTH_RESULT_URL is invalid.",
        )

    if (
        settings.app_env.lower() != "development"
        and parsed_url.scheme != "https"
    ):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "SHOPIFY_OAUTH_RESULT_URL must use HTTPS "
                "outside development."
            ),
        )

    query_items = parse_qsl(
        parsed_url.query,
        keep_blank_values=True,
    )

    query_items.append(("status", status_value))

    if connection_id is not None:
        query_items.append(
            ("connection_id", connection_id)
        )

    if shop_domain is not None:
        query_items.append(
            ("shop", shop_domain)
        )

    if error_code is not None:
        query_items.append(
            ("error", error_code)
        )

    redirect_url = urlunparse(
        parsed_url._replace(
            query=urlencode(query_items)
        )
    )

    response = RedirectResponse(
        url=redirect_url,
        status_code=status.HTTP_303_SEE_OTHER,
    )

    response.delete_cookie(
        key=settings.shopify_oauth_cookie_name,
        path=(
            f"{settings.api_v1_prefix}"
            "/connectors/shopify/callback/"
        ),
    )
    response.headers["Cache-Control"] = "no-store"

    return response


def _set_state_cookie(
    response: Response,
    *,
    signed_state_cookie: str,
) -> None:
    """Set the short-lived browser-bound OAuth state cookie."""

    response.set_cookie(
        key=settings.shopify_oauth_cookie_name,
        value=signed_state_cookie,
        max_age=(
            max(
                2,
                settings.shopify_oauth_state_ttl_minutes,
            )
            * 60
        ),
        path=(
            f"{settings.api_v1_prefix}"
            "/connectors/shopify/callback/"
        ),
        secure=settings.shopify_oauth_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"


@router.post(
    "/authorize/",
    response_model=ShopifyOAuthAuthorizeResponse,
    status_code=status.HTTP_200_OK,
    summary="Start secure Shopify authorization",
)
async def authorize_shopify(
    payload: ShopifyOAuthAuthorizeRequest,
    response: Response,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ShopifyOAuthAuthorizeResponse:
    """Create state, set an HttpOnly cookie and return Shopify's URL."""

    try:
        result = await shopify_oauth_service.start_authorization(
            session,
            current_user=current_user,
            payload=payload,
        )

    except ShopifyOAuthPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    except ShopifyOAuthConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ShopifyOAuthValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except (
        ShopifyOAuthConfigurationError,
        ShopifyOAuthProcessingError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    _set_state_cookie(
        response,
        signed_state_cookie=result.signed_state_cookie,
    )

    return result.response


@router.get(
    "/launch/",
    include_in_schema=False,
    status_code=status.HTTP_303_SEE_OTHER,
)
async def launch_shopify_authorization(
    state_value: str = Query(
        alias="state",
        min_length=20,
        max_length=500,
    ),
    shop: str = Query(
        min_length=3,
        max_length=500,
    ),
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> RedirectResponse:
    """Set the OAuth cookie first-party, then continue to Shopify."""

    try:
        result = await shopify_oauth_service.prepare_launch(
            session,
            state=state_value,
            shop=shop,
        )
    except ShopifyOAuthValidationError as exc:
        logger.warning(
            "Shopify OAuth launch rejected: shop=%s reason=%s",
            shop,
            str(exc),
        )
        return _result_redirect(
            status_value="error",
            error_code="authorization_expired",
        )
    except (
        ShopifyOAuthConfigurationError,
        ShopifyOAuthProcessingError,
    ) as exc:
        logger.exception(
            "Shopify OAuth launch failed: shop=%s reason=%s",
            shop,
            str(exc),
        )
        return _result_redirect(
            status_value="error",
            error_code="connection_failed",
        )

    response = RedirectResponse(
        url=result.authorization_url,
        status_code=status.HTTP_303_SEE_OTHER,
    )
    _set_state_cookie(
        response,
        signed_state_cookie=result.signed_state_cookie,
    )

    return response


@router.get(
    "/callback/",
    status_code=status.HTTP_303_SEE_OTHER,
    summary="Complete Shopify authorization",
)
async def shopify_callback(
    request: Request,
    code: str = Query(
        min_length=1,
        max_length=2048,
    ),
    hmac_value: str = Query(
        alias="hmac",
        min_length=32,
        max_length=256,
    ),
    shop: str = Query(
        min_length=3,
        max_length=500,
    ),
    state_value: str = Query(
        alias="state",
        min_length=20,
        max_length=500,
    ),
    timestamp: str = Query(
        min_length=1,
        max_length=30,
    ),
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> RedirectResponse:
    """Validate Shopify, save encrypted tokens and redirect safely."""

    del hmac_value

    signed_state_cookie = request.cookies.get(
        settings.shopify_oauth_cookie_name
    )

    try:
        result = await shopify_oauth_service.complete_authorization(
            session,
            raw_query=request.url.query,
            code=code,
            shop=shop,
            state=state_value,
            timestamp=timestamp,
            signed_state_cookie=signed_state_cookie,
        )

    except ShopifyOAuthValidationError as exc:
        logger.warning(
            "Shopify OAuth callback rejected: shop=%s "
            "state_cookie_present=%s reason=%s",
            shop,
            signed_state_cookie is not None,
            str(exc),
        )

        return _result_redirect(
            status_value="error",
            error_code="invalid_callback",
        )

    except ShopifyOAuthConflictError as exc:
        logger.warning(
            "Shopify OAuth store conflict: shop=%s reason=%s",
            shop,
            str(exc),
        )

        return _result_redirect(
            status_value="error",
            error_code="store_already_connected",
        )

    except ShopifyOAuthPermissionError as exc:
        logger.warning(
            "Shopify OAuth permission rejected: shop=%s reason=%s",
            shop,
            str(exc),
        )

        return _result_redirect(
            status_value="error",
            error_code="authorization_revoked",
        )

    except ShopifyOAuthProcessingError as exc:
        logger.exception(
            "Shopify OAuth processing failed: shop=%s reason=%s",
            shop,
            str(exc),
        )

        return _result_redirect(
            status_value="error",
            error_code="connection_failed",
        )

    return _result_redirect(
        status_value="success",
        connection_id=str(result.connection_id),
        shop_domain=result.shop_domain,
    )
