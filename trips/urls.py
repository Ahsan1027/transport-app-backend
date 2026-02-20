from django.urls import path
from . import views, auth_views

urlpatterns = [
    path("plan/", views.plan_trip),
    path("trips/", views.list_trips),
    path("auth/register/", auth_views.register),
    path("auth/login/", auth_views.login),
    path("auth/logout/", auth_views.logout),
    path("auth/me/", auth_views.me),
]
