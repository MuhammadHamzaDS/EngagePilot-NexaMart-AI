from django.urls import path

from .views import (
    FabricListView,
    FabricDetailView,
    FabricCitiesView,
    FabricWeatherView,
    FabricCompareView,
    FabricRecommendView,
)

app_name = "fabric_intelligence"

urlpatterns = [
    path("fabrics/", FabricListView.as_view(), name="fabrics"),
    path("cities/", FabricCitiesView.as_view(), name="cities"),
    path("weather/", FabricWeatherView.as_view(), name="weather"),
    path("compare/", FabricCompareView.as_view(), name="compare"),
    path("recommend/", FabricRecommendView.as_view(), name="recommend"),
    path("detail/<str:name>/", FabricDetailView.as_view(), name="detail"),
]
