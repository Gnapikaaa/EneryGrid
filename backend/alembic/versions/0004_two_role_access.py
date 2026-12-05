"""Simplify application roles to Admin and Viewer.

Revision ID: 0004_two_role_access
Revises: 0003_phase2e_analytics
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0004_two_role_access"
down_revision: str | Sequence[str] | None = "0003_phase2e_analytics"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Retain every account, but reduce legacy intermediate roles to read-only Viewer.
    op.execute(
        sa.text(
            "UPDATE users SET role = 'viewer' "
            "WHERE role IN ('facility_manager', 'utility_engineer')"
        )
    )
    op.drop_constraint(op.f("ck_users_valid_role"), "users", type_="check")
    op.create_check_constraint(
        op.f("ck_users_valid_role"), "users", "role IN ('admin', 'viewer')"
    )


def downgrade() -> None:
    # New two-role accounts remain valid under the broader historical constraint.
    op.drop_constraint(op.f("ck_users_valid_role"), "users", type_="check")
    op.create_check_constraint(
        op.f("ck_users_valid_role"),
        "users",
        "role IN ('admin', 'facility_manager', 'utility_engineer', 'viewer')",
    )
