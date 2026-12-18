from django.urls import path
from .whatsapp_views import WhatsAppLinkCodeView, WhatsAppLinkStatusView, WhatsAppLinkRevokeView, WhatsAppIdentityView, WhatsAppBindView

from .customer_action_views import CustomerActionView
from .widget_views import EngagePilotCustomerWidgetSessionView
from .views import (
    CancelOrderView,
    CartAddItemView,
    CartClearView,
    CartGetView,
    CartRemoveItemView,
    CartUpdateQuantityView,
    CheckoutPrepareView,
    HealthView,
    InventoryCheckView,
    InventoryUpdateView,
    OrdersListView,
    ProductSearchView,
    ResolveCustomerOrderView,
)


app_name = "engagepilot_integration"


urlpatterns = [
    path("whatsapp/link-code/", WhatsAppLinkCodeView.as_view(), name="whatsapp-link-code"),
    path("whatsapp/status/", WhatsAppLinkStatusView.as_view(), name="whatsapp-status"),
    path("whatsapp/unlink/", WhatsAppLinkRevokeView.as_view(), name="whatsapp-unlink"),
    path("whatsapp/identity/", WhatsAppIdentityView.as_view(), name="whatsapp-identity"),
    path("whatsapp/bind/", WhatsAppBindView.as_view(), name="whatsapp-bind"),

    path(
        "capabilities/customer/action/",
        CustomerActionView.as_view(),
        name="customer-action",
    ),
    # Accept both forms so embedded widgets are robust even when a host
    # normalizes endpoint URLs differently. The canonical URL keeps the
    # trailing slash; the alias avoids POST redirects through APPEND_SLASH.
    path(
        "widget/customer-session",
        EngagePilotCustomerWidgetSessionView.as_view(),
    ),
    path(
        "widget/customer-session/",
        EngagePilotCustomerWidgetSessionView.as_view(),
        name="widget-customer-session",
    ),
    path(
        "health/",
        HealthView.as_view(),
        name="health",
    ),
    path(
        "capabilities/products/search/",
        ProductSearchView.as_view(),
        name="products-search",
    ),
    path(
        "capabilities/inventory/check/",
        InventoryCheckView.as_view(),
        name="inventory-check",
    ),
    path(
        "capabilities/inventory/update/",
        InventoryUpdateView.as_view(),
        name="inventory-update",
    ),
    path(
        "capabilities/cart/add-item/",
        CartAddItemView.as_view(),
        name="cart-add-item",
    ),
    path(
        "capabilities/cart/get/",
        CartGetView.as_view(),
        name="cart-get",
    ),
    path(
        "capabilities/cart/remove-item/",
        CartRemoveItemView.as_view(),
        name="cart-remove-item",
    ),
    path(
        "capabilities/cart/update-quantity/",
        CartUpdateQuantityView.as_view(),
        name="cart-update-quantity",
    ),
    path(
        "capabilities/cart/clear/",
        CartClearView.as_view(),
        name="cart-clear",
    ),
    path(
        "capabilities/orders/list/",
        OrdersListView.as_view(),
        name="orders-list",
    ),
    path(
        "capabilities/orders/resolve/",
        ResolveCustomerOrderView.as_view(),
        name="orders-resolve",
    ),
    path(
        "capabilities/orders/cancel/",
        CancelOrderView.as_view(),
        name="orders-cancel",
    ),
    path(
        "capabilities/checkout/prepare/",
        CheckoutPrepareView.as_view(),
        name="checkout-prepare",
    ),
]

from .lifecycle_views import LifecyclePending, LifecycleEvent, LifecycleAck
urlpatterns += [
    path('whatsapp/lifecycle/pending/', LifecyclePending.as_view(),name='lifecycle-pending'),
    path('whatsapp/lifecycle/event/', LifecycleEvent.as_view(),name='lifecycle-event'),
    path('whatsapp/lifecycle/ack/', LifecycleAck.as_view(),name='lifecycle-ack'),
]

# NEXAMART_V3_URLS
from .whatsapp_signup_views import (
    WhatsAppSignupStart, WhatsAppSignupVerify, WhatsAppPasswordPage, WhatsAppSignupComplete,
)
urlpatterns += [
    path('whatsapp/signup/start/', WhatsAppSignupStart.as_view(), name='whatsapp-signup-start'),
    path('whatsapp/signup/verify/', WhatsAppSignupVerify.as_view(), name='whatsapp-signup-verify'),
    path('whatsapp/password-setup/', WhatsAppPasswordPage.as_view(), name='whatsapp-password-page'),
    path('whatsapp/signup/complete/', WhatsAppSignupComplete.as_view(), name='whatsapp-signup-complete'),
]


# NEXAMART_TICKET_NOTIFICATION_API
from .ticket_notification_views import (
    TicketNoticePending,
    TicketNoticeEvent,
    TicketNoticeAck,
)

urlpatterns += [
    path(
        "whatsapp/ticket-notify/pending/",
        TicketNoticePending.as_view(),
        name="wa-ticket-notify-pending",
    ),
    path(
        "whatsapp/ticket-notify/event/",
        TicketNoticeEvent.as_view(),
        name="wa-ticket-notify-event",
    ),
    path(
        "whatsapp/ticket-notify/ack/",
        TicketNoticeAck.as_view(),
        name="wa-ticket-notify-ack",
    ),
]


# NEXAMART_TICKET_DELIVERY_RESULT_V1
from .ticket_notification_views import TicketNoticeResult

urlpatterns += [
    path(
        "whatsapp/ticket-notify/result/",
        TicketNoticeResult.as_view(),
        name="wa-ticket-notify-result",
    ),
]
