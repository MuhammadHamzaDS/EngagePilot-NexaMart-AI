from app.capabilities.cart_add_item import (
    CartAddItemHandler,
)
from app.capabilities.cart_clear import (
    CartClearHandler,
)
from app.capabilities.cart_get import (
    CartGetHandler,
)
from app.capabilities.cart_remove_item import (
    CartRemoveItemHandler,
)
from app.capabilities.cart_update_quantity import (
    CartUpdateQuantityHandler,
)
from app.capabilities.checkout_prepare import (
    CheckoutPrepareHandler,
)
from app.capabilities.inventory_check import (
    InventoryCheckHandler,
)
from app.capabilities.inventory_update import (
    InventoryUpdateHandler,
)
from app.capabilities.orders_cancel import (
    OrdersCancelHandler,
)
from app.capabilities.orders_list import (
    OrdersListHandler,
)
from app.capabilities.products_search import (
    ProductsSearchHandler,
)
from app.capabilities.registry import (
    capability_handler_registry,
)


capability_handler_registry.register(
    CartAddItemHandler()
)

capability_handler_registry.register(
    CartGetHandler()
)

capability_handler_registry.register(
    CartRemoveItemHandler()
)

capability_handler_registry.register(
    CartUpdateQuantityHandler()
)

capability_handler_registry.register(
    CartClearHandler()
)

capability_handler_registry.register(
    CheckoutPrepareHandler()
)

capability_handler_registry.register(
    ProductsSearchHandler()
)

capability_handler_registry.register(
    InventoryCheckHandler()
)

capability_handler_registry.register(
    InventoryUpdateHandler()
)

capability_handler_registry.register(
    OrdersListHandler()
)

capability_handler_registry.register(
    OrdersCancelHandler()
)


__all__ = [
    "capability_handler_registry",
    "CartAddItemHandler",
    "CartGetHandler",
    "CartRemoveItemHandler",
    "CartUpdateQuantityHandler",
    "CartClearHandler",
    "CheckoutPrepareHandler",
    "ProductsSearchHandler",
    "InventoryCheckHandler",
    "InventoryUpdateHandler",
    "OrdersListHandler",
    "OrdersCancelHandler",
]

# Customer actions are registered individually so policy gates apply per action.
from app.capabilities.customer_actions import CUSTOMER_ACTION_SPECS, CustomerActionHandler
for _spec in CUSTOMER_ACTION_SPECS:
    capability_handler_registry.register(CustomerActionHandler(_spec))
