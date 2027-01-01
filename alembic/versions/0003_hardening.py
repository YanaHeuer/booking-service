"""case-insensitive unique email, server-side created_at, index on bookings.user_id

Revision ID: 0003_hardening
Revises: 0002_range_exclude_constraint
Create Date: 2027-01-01
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_hardening"
down_revision = "0002_range_exclude_constraint"
branch_labels = None
depends_on = None

TABLES = ("users", "resources", "bookings")


def upgrade() -> None:
    duplicates = op.get_bind().scalar(
        sa.text(
            "SELECT count(*) FROM "
            "(SELECT 1 FROM users GROUP BY lower(email) HAVING count(*) > 1) AS d"
        )
    )
    if duplicates:
        raise RuntimeError(
            f"{duplicates} email(s) differ only by letter case. Merge those accounts first."
        )
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")
    op.drop_index("ix_users_email", table_name="users")
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)
    op.create_index("ix_bookings_user_id", "bookings", ["user_id"])
    for table in TABLES:
        op.alter_column(table, "created_at", server_default=sa.func.now())


def downgrade() -> None:
    for table in TABLES:
        op.alter_column(table, "created_at", server_default=None)
    op.drop_index("ix_bookings_user_id", table_name="bookings")
    op.drop_index("uq_users_email_lower", table_name="users")
    op.create_index("ix_users_email", "users", ["email"], unique=True)
