from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.api_security.error_views import (
    custom_page_not_found,
    custom_server_error,
)


urlpatterns = [
    path(
        "api/digital-wardrobe/",
        include("apps.digital_wardrobe.urls"),
    ),

    path(
        "api/outfit-recommender/",
        include("apps.outfit_recommender.urls"),
    ),

    path("api/product-comparison/", include("apps.product_comparison.urls")),
    path("api/fabric-intelligence/", include("apps.fabric_intelligence.urls")),
    path("api/size-finder/", include("apps.size_finder.urls")),
    path("api/fashion-profile/", include("apps.fashion_profile.urls")),
    path("api/color-advisor/", include("apps.color_advisor.urls")),
    path("api/virtual-tryon/", include("apps.virtual_tryon.urls")),
    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "api/auth/",
        include("apps.accounts.urls"),
    ),

    path(
        "api/catalog/",
        include("apps.products.urls"),
    ),

    path(
        "api/cart/",
        include("apps.carts.urls"),
    ),

    path(
        "api/orders/",
        include("apps.orders.urls"),
    ),

    path(
        "api/tickets/",
        include("apps.tickets.urls"),
    ),

    path(
        "api/notifications/",
        include("apps.notifications.urls"),
    ),

    path(
        "api/reviews/",
        include("apps.reviews.urls"),
    ),

    path(
        "api/returns/",
        include("apps.returns.urls"),
    ),

    path(
        "api/payments/",
        include("apps.payments.urls"),
    ),

    path(
        "api/wishlist/",
        include("apps.wishlists.urls"),
    ),

    path(
        "api/coupons/",
        include("apps.coupons.urls"),
    ),

    path(
        "api/shipments/",
        include("apps.shipments.urls"),
    ),

    path(
        "api/reports/",
        include("apps.reports.urls"),
    ),

    path(
        "api/banners/",
        include("apps.banners.urls"),
    ),

    path(
        "api/recently-viewed/",
        include("apps.recently_viewed.urls"),
    ),

    path(
        "api/variants/",
        include("apps.variants.urls"),
    ),

    path(
        "api/inventory/",
        include("apps.inventory.urls"),
    ),

    path(
        "api/shipping-rates/",
        include("apps.shipping_rates.urls"),
    ),

    path(
        "api/store-settings/",
        include("apps.store_settings.urls"),
    ),

    path(
        "api/account-security/",
        include("apps.account_security.urls"),
    ),

    path(
        "api/email-notifications/",
        include("apps.email_notifications.urls"),
    ),

    path(
        "api/audit-logs/",
        include("apps.audit_logs.urls"),
    ),

    path(
        "api/whatsapp/flows/",
        include("apps.whatsapp_flows.urls"),
    ),
    path(
        "api/integrations/engagepilot/",
        include("apps.engagepilot_integration.urls"),
    ),
]


if getattr(
    settings,
    "ENABLE_API_DOCS",
    False,
):
    urlpatterns += [
        path(
            "api/schema/",
            SpectacularAPIView.as_view(),
            name="openapi-schema",
        ),

        path(
            "api/docs/",
            SpectacularSwaggerView.as_view(
                url_name="openapi-schema",
            ),
            name="swagger-ui",
        ),

        path(
            "api/redoc/",
            SpectacularRedocView.as_view(
                url_name="openapi-schema",
            ),
            name="redoc",
        ),

        path(
    "api/health/",
    include("apps.system_health.urls"),
),
    ]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )


handler404 = custom_page_not_found
handler500 = custom_server_error


# NexaMart local media serving
# Enable ONLY on the local development server.
from django.conf import settings
from django.conf.urls.static import static
import os

if (
    os.environ.get("NEXAMART_LOCAL_MEDIA") == "1"
    and not settings.DEBUG
):
    from django.urls import re_path
    from django.views.static import serve

    urlpatterns += [
        re_path(
            r"^media/(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]
