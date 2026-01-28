import asyncio
import contextlib
import json
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import messages
from app.ws.manager import ConnectionManager


class ChatManager:
    def __init__(self, redis_url: str, connection_manager: ConnectionManager):
        # Modern Redis client for Python 3.12+
        self.redis: Redis = Redis.from_url(redis_url, decode_responses=True)
        self.cm = connection_manager
        self.pubsub_channels = {}  # team_id (str) -> pubsub task
        self.background_tasks = set()

    async def send_message(
        self,
        team_id: UUID,
        user_id: UUID,
        content: str,
        session: AsyncSession,
    ):
        # Save to DB
        msg = messages.Message(team_id=team_id, user_id=user_id, content=content)
        session.add(msg)
        await session.commit()
        await session.refresh(msg)

        # Publish to Redis
        payload = json.dumps(
            {
                "team_id": str(team_id),
                "user_id": str(user_id),
                "content": content,
                "created_at": str(msg.created_at),
            }
        )
        await self.redis.publish(f"chat:team:{team_id}", payload)

    async def subscribe_team(self, team_id: UUID):
        # Modern async pubsub
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(f"chat:team:{team_id}")

        async def reader():
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                data = json.loads(message["data"])
                # Broadcast to all online users
                online_users = await self.redis.smembers(f"presence:team:{team_id}")
                for user_id_str in online_users:
                    if user_id_str in self.cm.active_connections:
                        for ws in self.cm.active_connections[user_id_str]:
                            with contextlib.suppress(Exception):
                                await ws.send_text(
                                    json.dumps({"type": "chat_message", **data})
                                )

        # Start background task
        task = asyncio.create_task(reader())
        self.background_tasks.add(task)
        task.add_done_callback(self.background_tasks.discard)
