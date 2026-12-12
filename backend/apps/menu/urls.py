from django.urls import path
from . import views

app_name = "menu"
urlpatterns = [
    path("trucks/<int:truck_id>/", views.PublicMenuList.as_view(), name="public-list"),
    path("<int:pk>/", views.PublicMenuDetail.as_view(), name="public-detail"),
    path("manage/trucks/<int:parent_id>/menus/", views.MenuList.as_view(), name="menu-list"),
    path("manage/menus/<int:pk>/", views.MenuDetail.as_view(), name="menu-detail"),
    path("manage/menus/<int:parent_id>/categories/", views.CategoryList.as_view(), name="category-list"),
    path("manage/categories/<int:pk>/", views.CategoryDetail.as_view(), name="category-detail"),
    path("manage/categories/<int:parent_id>/items/", views.ItemList.as_view(), name="item-list"),
    path("manage/items/<int:pk>/", views.ItemDetail.as_view(), name="item-detail"),
    path("manage/items/<int:parent_id>/modifier-groups/", views.GroupList.as_view(), name="group-list"),
    path("manage/modifier-groups/<int:pk>/", views.GroupDetail.as_view(), name="group-detail"),
    path("manage/modifier-groups/<int:parent_id>/options/", views.OptionList.as_view(), name="option-list"),
    path("manage/options/<int:pk>/", views.OptionDetail.as_view(), name="option-detail"),
]
