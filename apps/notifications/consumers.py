import json
from channels.generic.websocket import AsyncWebsocketConsumer

class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        if self.scope["user"].is_anonymous:
            await self.close()
            return

        self.user = self.scope["user"]
        self.group_name = f"user_{self.user.id}"

        # Join room group
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            # Leave room group
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )

    # Receive message from room group
    async def notification_push(self, event):
        message = event['message']
        notification_id = event.get('notification_id')
        url = event.get('url')
        title = event.get('title')
        
        # Send message to WebSocket
        await self.send(text_data=json.dumps({
            'message': message,
            'notification_id': notification_id,
            'url': url,
            'title': title
        }))
