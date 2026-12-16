import asyncio
from asgiref.sync import sync_to_async
from .tickets import consume
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from .auth import authorized


class EventConsumer(AsyncJsonWebsocketConsumer):
    kind = None
    parameter = None

    async def connect(self):
        self.pk = self.scope["url_route"]["kwargs"][self.parameter]
        self.group = f"{self.kind}.{self.pk}"
        self.joined = False
        self.timer = None
        # Browser uses a one-use subprotocol credential, not a query string.
        # Never echo the credential as the negotiated protocol.
        protocols = self.scope.get("subprotocols", [])
        if protocols:
            if len(protocols) != 2 or protocols[0] != "yantra.v1" or not protocols[1].startswith("ticket."):
                await self.close(code=4403)
                return
            original = self.scope.get("headers", [])
            if any(k.lower() in (b"authorization", b"x-order-token") for k, _ in original):
                await self.close(code=4403)
                return
            headers = await sync_to_async(consume, thread_sensitive=False)(protocols[1][7:], self.kind, self.pk)
            if headers is None:
                await self.close(code=4403)
                return
            self.scope["headers"] = original + headers
        if not await authorized(self.scope, self.kind, self.pk):
            await self.close(code=4403)
            return
        await self.channel_layer.group_add(self.group, self.channel_name)
        self.joined = True
        await self.accept(subprotocol='yantra.v1' if protocols else None)
        await self.send_json({"type": "subscribed", "resource": self.kind, "id": str(self.pk),
                              "instruction": "refresh_rest"})
        self.timer = asyncio.create_task(self.watch_access())

    async def watch_access(self):
        while True:
            await asyncio.sleep(30)
            if not await authorized(self.scope, self.kind, self.pk):
                await self.close(code=4403)
                return
            await self.channel_layer.group_add(self.group, self.channel_name)

    async def disconnect(self, code):
        if self.timer:
            self.timer.cancel()
            await asyncio.gather(self.timer, return_exceptions=True)
        if self.joined:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None, **kwargs):
        if text_data != '{"type":"ping"}' or bytes_data is not None:
            await self.close(code=4400)
            return
        if not await authorized(self.scope, self.kind, self.pk):
            await self.close(code=4403)
            return
        await self.send_json({"type": "pong"})

    async def order_event(self, event):
        if not await authorized(self.scope, self.kind, self.pk):
            await self.close(code=4403)
            return
        await self.send_json(event["message"])


class OrderConsumer(EventConsumer):
    kind = "order"
    parameter = "order_id"


class TruckConsumer(EventConsumer):
    kind = "truck"
    parameter = "truck_id"
