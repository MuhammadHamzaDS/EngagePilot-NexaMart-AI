from django.urls import path

from .views import (
    ProductComparisonView,
    ComparisonProductsView,
    ComparisonConfigView,
)

app_name = "product_comparison"

urlpatterns = [

    path(
        "compare/",
        ProductComparisonView.as_view(),
        name="compare",
    ),

    path(
        "products/",
        ComparisonProductsView.as_view(),
        name="products",
    ),

    path(
        "config/",
        ComparisonConfigView.as_view(),
        name="config",
    ),

]
