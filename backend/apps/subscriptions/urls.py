from django.urls import path
from . import views

app_name = "subscriptions"
urlpatterns = [
    path("plans/", views.PublicPlanList.as_view(), name="plans"),
    path("admin/plans/", views.AdminPlanList.as_view(), name="admin-plans"),
    path("admin/plans/<int:pk>/", views.AdminPlanDetail.as_view(), name="admin-plan"),
    path("", views.SubscriptionList.as_view(), name="list"),
    path("<int:pk>/", views.SubscriptionDetail.as_view(), name="detail"),
    path("<int:pk>/cancel/", views.CancelSubscription.as_view(), name="cancel"),
    path("<int:pk>/usage/", views.UsageList.as_view(), name="usage"),
    path("<int:pk>/billing/", views.BillingList.as_view(), name="billing"),
]
