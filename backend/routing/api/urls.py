from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view()),
    path("route-analyses/", views.RouteAnalysisView.as_view()),
]
