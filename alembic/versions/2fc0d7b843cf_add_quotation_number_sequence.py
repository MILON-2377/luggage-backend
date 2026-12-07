"""defer quotation current version foreign key

Revision ID: 2fc0d7b843cf
Revises: cba4415b0d61
Create Date: 2026-12-02 23:27:27.264756
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2fc0d7b843cf"
down_revision: Union[str, Sequence[str], None] = "cba4415b0d61"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE quotations
        ALTER CONSTRAINT fk_quotations_current_version_id
        DEFERRABLE INITIALLY DEFERRED
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE quotations
        ALTER CONSTRAINT fk_quotations_current_version_id
        NOT DEFERRABLE
        """
    )