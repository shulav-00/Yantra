from django.urls import path
from . import views

app_name = "cart"
urlpatterns = [
    path("guest/", views.GuestCreate.as_view(), name="guest"),
    path("", views.CartList.as_view(), name="list"),
    path("merge/", views.MergeCart.as_view(), name="merge"),
    path("admin/", views.AdminCartList.as_view(), name="admin"),
    path("<int:pk>/", views.CartDetail.as_view(), name="detail"),
    path("<int:pk>/items/", views.CartItems.as_view(), name="items"),
    path("<int:pk>/items/<int:line_id>/", views.CartItemDetail.as_view(), name="item-detail"),
]
