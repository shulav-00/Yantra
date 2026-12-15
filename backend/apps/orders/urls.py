from django.urls import path
from . import views

app_name = "orders"
urlpatterns = [
    path("checkout/", views.Checkout.as_view(), name="checkout"),
    path("", views.CustomerList.as_view(), name="list"),
    path("admin/", views.AdminList.as_view(), name="admin"),
    path("<uuid:pk>/", views.CustomerDetail.as_view(), name="detail"),
    path("<uuid:pk>/cancel/", views.CustomerCancel.as_view(), name="cancel"),
    path("manage/trucks/<int:truck_id>/", views.ManagedList.as_view(), name="managed-list"),
    path("manage/<uuid:pk>/", views.ManagedDetail.as_view(), name="managed-detail"),
    path("manage/<uuid:pk>/<str:action>/", views.ManagedAction.as_view(), name="action"),
]
