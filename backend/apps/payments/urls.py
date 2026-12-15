from django.urls import path
from . import views

app_name = "payments"
urlpatterns = [
    path("orders/<uuid:pk>/", views.OrderPayment.as_view()),
    path("admin/trucks/<int:truck_id>/account/", views.AccountView.as_view()),
    path("admin/trucks/<int:truck_id>/invoice/", views.GenerateInvoice.as_view()),
    path("invoices/", views.InvoiceList.as_view()),
    path("invoices/<uuid:pk>/", views.InvoicePayment.as_view()),
    path("webhooks/stripe/", views.StripeWebhook.as_view()),
    path("webhooks/stripe-connect/", views.ConnectWebhook.as_view()),
]
