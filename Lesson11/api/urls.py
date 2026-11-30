from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("tours/", views.TourListCreateView.as_view(), name="tour_list"),
    path("tours/<int:pk>/", views.TourDetailView.as_view(), name="tour_detail"),
    path("tours/<int:pk>/price/", views.TourPriceView.as_view(), name="tour_price"),
]
