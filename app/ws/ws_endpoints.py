from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.deps import DBSession, TeamMemberUser
from app.ws.chat import ChatManager
from app.ws.manager import ConnectionManager

router = APIRouter()

manager = ConnectionManager(redis_url="redis://localhost")
chat_manager = ChatManager(redis_url="redis://localhost", connection_manager=manager)


@router.websocket("/ws/team/{team_id}")
async def team_ws(
    websocket: WebSocket,
    team_id: UUID,  # ✅ UUID path param
    team_user: TeamMemberUser,  # ✅ Verified + team member
    session: DBSession,  # ✅ Async DB
):
    """
    WebSocket endpoint.

    - User is verified
    - User belongs to team
    - DB session injected.
    """
    # Connect via presence manager
    await manager.connect(websocket, team_user.user.id, team_id)

    # Subscribe to chat
    await chat_manager.subscribe_team(team_id)

    try:
        while True:
            data = await websocket.receive_text()
            await chat_manager.send_message(
                team_id, team_user.user.id, data, session=session
            )
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
