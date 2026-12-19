"""add review enum check constraints

Revision ID: 34dc3f291791
Revises: f752f339bcba
Create Date: 2026-12-19 04:41:52.639493

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '34dc3f291791'
down_revision: Union[str, Sequence[str], None] = 'f752f339bcba'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        op.f("ck_reviews_review_status"),
        "reviews",
        "status IN ('pending', 'approved', 'rejected')",
    )
    op.create_check_constraint(
        op.f("ck_reviews_review_source"),
        "reviews",
        "source IN ('public', 'admin')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_reviews_review_source"), "reviews", type_="check")
    op.drop_constraint(op.f("ck_reviews_review_status"), "reviews", type_="check")