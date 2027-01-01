"""replace weak (resource_id, start_time) unique constraint with a real
overlap-proof EXCLUDE constraint on the booking time range

The old UniqueConstraint("resource_id", "start_time") only rejected two
bookings starting at the exact same instant. It did nothing to stop e.g.
10:00-11:00 and 10:30-11:30 for the same resource from both being inserted,
which is the actual double-booking bug this table exists to prevent.

Revision ID: 0002_range_exclude_constraint
Revises: 0001_initial
Create Date: 2026-07-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_range_exclude_constraint"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Needed for the "=" operator class on a plain (non-range) column to be
    # usable inside a GiST EXCLUDE constraint.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.drop_constraint("uq_resource_start_time", "bookings", type_="unique")

    op.execute(
        """
        ALTER TABLE bookings
        ADD CONSTRAINT ex_booking_no_overlap
        EXCLUDE USING gist (
            resource_id WITH =,
            tstzrange(start_time, end_time, '[)') WITH &&
        )
        WHERE (status <> 'CANCELLED')
        """
    )


def downgrade() -> None:
    # Alembic's drop_constraint has no "exclude" type.
    op.execute("ALTER TABLE bookings DROP CONSTRAINT ex_booking_no_overlap")
    op.create_unique_constraint("uq_resource_start_time", "bookings", ["resource_id", "start_time"])
