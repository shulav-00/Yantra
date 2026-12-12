from django.urls import path
from . import views

app_name = "foodtrucks"
urlpatterns = [
    path("", views.PublicTruckList.as_view(), name="public-list"),
    path("<int:pk>/", views.PublicTruckDetail.as_view(), name="public-detail"),
    path("manage/", views.ManagedTruckList.as_view(), name="manage-list"),
    path("manage/<int:pk>/", views.ManagedTruckDetail.as_view(), name="manage-detail"),
    path("manage/<int:pk>/owners/", views.TruckMembershipView.as_view(), name="owners"),
]
