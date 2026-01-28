"""
create system user.

Revision ID: f9223d735451
Revises: 74676a46c017
Create Date: 2026-01-26 14:03:54.229382

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.core.constants import SYSTEM_USER_ID

# revision identifiers, used by Alembic.
revision: str = "f9223d735451"
down_revision: str | Sequence[str] | None = "74676a46c017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    conn = op.get_bind()

    # ✅ Insert system user ONLY if it doesn't already exist
    conn.execute(
        sa.text(
            """
            INSERT INTO users (
                id,
                email,
                user_name,
                full_name,
                hashed_password,
                role,
                is_verified
            )
            SELECT
                :id,
                'system@yourapp.com',
                'system',
                'System',
                '',
                'system',
                TRUE
            WHERE NOT EXISTS (
                SELECT 1 FROM users WHERE id = :id
            )
            """,
        ),
        {"id": str(SYSTEM_USER_ID)},
    )


def downgrade() -> None:
    """Downgrade schema."""
    conn = op.get_bind()

    # ⚠️ Optional: usually we do NOT delete system users
    conn.execute(
        sa.text(
            """
            DELETE FROM users WHERE id = :id
            """,
        ),
        {"id": str(SYSTEM_USER_ID)},
    )
