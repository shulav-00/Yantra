from django.urls import path
from .views import BrowserTicketView

urlpatterns = [path("ticket/", BrowserTicketView.as_view(), name="realtime-ticket")]
