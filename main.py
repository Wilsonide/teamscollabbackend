import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import (
    auth_router,
    email_verification_router,
    team_members_router,
    teams_invites_router,
    teams_router,
    ws_router,
)


def main():
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router)
    app.include_router(teams_router)
    app.include_router(email_verification_router)
    app.include_router(teams_invites_router)
    app.include_router(team_members_router)
    app.include_router(ws_router)  # Uncomment if WebSocket routes are needed

    uvicorn.run(app, host="localhost", port=8001)


if __name__ == "__main__":
    main()
