from django.urls import path
from .consumers import OrderConsumer, TruckConsumer

websocket_urlpatterns = [
    path("ws/v1/orders/<uuid:order_id>/", OrderConsumer.as_asgi()),
    path("ws/v1/trucks/<int:truck_id>/orders/", TruckConsumer.as_asgi()),
]
