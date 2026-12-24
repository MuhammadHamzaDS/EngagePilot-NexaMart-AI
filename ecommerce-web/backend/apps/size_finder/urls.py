from django.urls import path

from .views import (
    SizeRecommendationView,
    SizeFinderProductsView,
    ProductSizeChartView,
)

app_name = "size_finder"

urlpatterns = [

    path(
        "recommend/",
        SizeRecommendationView.as_view(),
        name="recommend",
    ),

    path(
        "products/",
        SizeFinderProductsView.as_view(),
        name="products",
    ),

    path(
        "chart/<slug:slug>/",
        ProductSizeChartView.as_view(),
        name="chart",
    ),

]
