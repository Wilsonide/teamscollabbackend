# TeamsCollab API

## Overview
High-performance real-time collaboration backend built with FastAPI and PostgreSQL. It manages multi-tenant team structures, secure invitation workflows, and persistent WebSocket communication for synchronized team activities.

## Features
- FastAPI: Asynchronous web framework for high-concurrency API handling.
- SQLAlchemy & Alembic: Database toolkit and migration management for PostgreSQL.
- Redis Presence: Real-time tracking of user connectivity and team status.
- WebSockets: Low-latency communication layer for team-wide messaging and events.
- JWT & Refresh Tokens: Secure stateless authentication with rotating refresh token support.
- SMTP Integration: Automated email dispatch for account verification and team invitations.

## Getting Started
### Installation
1. Clone the repository:
   ```bash
   git clone https://github.com/Wilsonide/teamscollabbackend.git
   cd teamscollabbackend
   ```
2. Set up a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install .
   ```
3. Run database migrations:
   ```bash
   alembic upgrade head
   ```
4. Start the development server:
   ```bash
   python main.py
   ```

### Environment Variables
Create a `.env` file in the root directory with the following variables:
```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/dbname
SECRET_KEY=your_super_secret_key_at_least_32_chars
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
DOMAIN=http://localhost:8001
FRONTEND_URL=http://localhost:5173
```

## API Documentation
### Base URL
`http://localhost:8001`

### Endpoints

#### POST /auth/signup
**Request**:
```json
{
  "email": "user@example.com",
  "password": "strongpassword123",
  "full_name": "John Doe",
  "user_name": "johndoe",
  "invite_token": "optional_token_string"
}
```
**Response**:
```json
{
  "message": "Signup successful, check your email for verification.",
  "user_id": "uuid-string"
}
```
**Errors**:
- 409: User already exists

#### POST /auth/login
**Request**:
```json
{
  "email": "user@example.com",
  "password": "strongpassword123"
}
```
**Response**:
```json
{
  "id": "uuid-string",
  "email": "user@example.com",
  "username": "johndoe",
  "fullname": "John Doe",
  "role": "user",
  "is_verified": true,
  "access_token": "jwt_string"
}
```
**Errors**:
- 403: Invalid credentials

#### POST /auth/refresh
**Request**:
Requires `refreshToken` cookie.
**Response**:
```json
{
  "accessToken": "new_jwt_string"
}
```
**Errors**:
- 401: Missing or expired refresh token

#### POST /auth/verify-email/send
**Request**:
Requires Authorization Header.
**Response**:
```json
{
  "message": "Verification email sent"
}
```

#### GET /teams/
**Request**:
Requires Authorization Header.
**Response**:
```json
[
  {
    "id": "uuid-string",
    "name": "Engineering Team",
    "description": "Backend development squad"
  }
]
```

#### POST /teams/
**Request**:
```json
{
  "name": "Design Team",
  "description": "UI/UX collaboration space"
}
```
**Response**:
```json
{
  "id": "uuid-string",
  "name": "Design Team",
  "description": "UI/UX collaboration space"
}
```

#### POST /teams/{team_id}/invites/
**Request**:
```json
{
  "invitee_email": "colleague@example.com"
}
```
**Response**:
```json
{
  "id": "uuid-string",
  "team_id": "uuid-string",
  "invitee_email": "colleague@example.com",
  "expires_at": "2026-01-30T14:00:00Z",
  "used": false
}
```
**Errors**:
- 403: Admin privileges required

#### GET /teams/team-invites/preview
**Request**:
`?token=raw_token_string`
**Response**:
```json
{
  "team_id": "uuid-string",
  "team_name": "Engineering Team",
  "invitee_email": "user@example.com",
  "expires_at": "2026-01-30T14:00:00Z",
  "is_expired": false,
  "is_used": false,
  "requires_signup": true
}
```

#### GET /teams/{team_id}/members/
**Request**:
Requires Authorization Header.
**Response**:
```json
[
  {
    "id": "uuid-string",
    "user_id": "uuid-string",
    "team_id": "uuid-string",
    "role": "admin",
    "joined_at": "2026-01-26T10:00:00Z"
  }
]
```

#### WS /ws/team/{team_id}
**Request**:
WebSocket upgrade request with Bearer token.
**Functionality**:
- Handles real-time message broadcasting.
- Tracks presence (online/offline) via Redis.
- Synchronizes message history with PostgreSQL.

## Technologies Used
| Technology | Purpose | Link |
| :--- | :--- | :--- |
| FastAPI | API Framework | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/) |
| SQLAlchemy | SQL Toolkit/ORM | [sqlalchemy.org](https://www.sqlalchemy.org/) |
| Redis | Real-time Presence | [redis.io](https://redis.io/) |
| PostgreSQL | Database | [postgresql.org](https://www.postgresql.org/) |
| Alembic | Migrations | [alembic.sqlalchemy.org](https://alembic.sqlalchemy.org/) |
| Python-Jose | JWT Security | [github.com/mpdavis/python-jose](https://github.com/mpdavis/python-jose) |

## Contributing
- Fork the repository.
- Create a feature branch for your changes.
- Ensure all code follows PEP 8 standards.
- Submit a pull request with detailed descriptions of modifications.

## Author Info
- **Wilsonide**
- [GitHub](https://github.com/Wilsonide)
- [LinkedIn](https://www.linkedin.com/in/wilsonide)
- [Twitter](https://twitter.com/wilsonide)

![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=flat&logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat&logo=postgresql)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat&logo=redis)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python)

[![Readme was generated by Dokugen](https://img.shields.io/badge/Readme%20was%20generated%20by-Dokugen-brightgreen)](https://www.npmjs.com/package/dokugen)