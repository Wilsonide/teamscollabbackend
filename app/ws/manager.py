import contextlib
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect
from redis.asyncio import Redis


class ConnectionManager:
    def __init__(self, redis_url: str):
        # Modern Redis client
        self.redis: Redis = Redis.from_url(redis_url, decode_responses=True)
        # user_id -> set of WebSockets
        self.active_connections: dict[str, set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, team_id: UUID, user_id: UUID):
        # Accept WebSocket connection
        await websocket.accept()

        # Save state on websocket
        websocket.state.user_id = str(user_id)
        websocket.state.team_id = str(team_id)

        # Track in-memory connections
        uid_str = str(user_id)
        if uid_str not in self.active_connections:
            self.active_connections[uid_str] = set()
        self.active_connections[uid_str].add(websocket)

        # Update Redis presence
        await self._user_connected(user_id, team_id)
        return user_id

    async def disconnect(self, websocket: WebSocket):
        user_id = websocket.state.user_id
        team_id = websocket.state.team_id

        # Remove from in-memory connections
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

        # Update Redis presence
        await self._user_disconnected(UUID(user_id), UUID(team_id))

    # ------------------ Redis Presence ------------------ #
    async def _user_connected(self, user_id: UUID, team_id: UUID):
        user_key = f"presence:user:{user_id}"
        team_key = f"presence:team:{team_id}"

        # Increment connection count for user
        conn_count = await self.redis.incr(user_key)
        # Add user to team set
        await self.redis.sadd(team_key, str(user_id))

        if conn_count == 1:
            # Broadcast "user_online" only if first connection
            await self._broadcast_team_event(team_id, f"user_online:{user_id}")

    async def _user_disconnected(self, user_id: UUID, team_id: UUID):
        user_key = f"presence:user:{user_id}"
        team_key = f"presence:team:{team_id}"

        # Decrement connection count
        conn_count = await self.redis.decr(user_key)
        if conn_count <= 0:
            await self.redis.srem(team_key, str(user_id))
            await self.redis.delete(user_key)
            await self._broadcast_team_event(team_id, f"user_offline:{user_id}")

    async def _broadcast_team_event(self, team_id: UUID, message: str):
        team_key = f"presence:team:{team_id}"
        online_users = await self.redis.smembers(team_key)

        for user_id_str in online_users:
            if user_id_str in self.active_connections:
                for ws in self.active_connections[user_id_str]:
                    with contextlib.suppress(WebSocketDisconnect):
                        await ws.send_text(message)
