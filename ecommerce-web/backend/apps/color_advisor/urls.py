from django.urls import path
from .views import ColorAdvisorView

urlpatterns = [
    path("analyze/", ColorAdvisorView.as_view()),
]
