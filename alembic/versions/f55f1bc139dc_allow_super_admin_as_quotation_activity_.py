"""allow super admin as quotation activity actor

Revision ID: f55f1bc139dc
Revises: b9b585e94627
Create Date: 2026-12-04 01:33:30.103480

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'f55f1bc139dc'
down_revision: Union[str, Sequence[str], None] = 'b9b585e94627'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.drop_constraint(
        op.f("fk_quotations_current_version_id"),
        "quotations",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "fk_quotations_current_version_id",
        "quotations",
        "quotation_versions",
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
        initially="DEFERRED",
        deferrable=True,
        use_alter=True,
    )

    op.drop_constraint(
        "quotation_activity_actor_type",
        "quotation_activities",
        type_="check",
    )
    op.create_check_constraint(
        "quotation_activity_actor_type",
        "quotation_activities",
        "actor_type IN ('admin', 'super_admin', 'customer', 'system')",
    )

    op.drop_constraint(
        "ck_quotation_activities_admin_id_only_for_admin",
        "quotation_activities",
        type_="check",
    )
    op.create_check_constraint(
        "ck_quotation_activities_admin_id_only_for_admin",
        "quotation_activities",
        "actor_type IN ('admin', 'super_admin') OR actor_admin_id IS NULL",
    )



def downgrade() -> None:
    op.drop_constraint(
        "ck_quotation_activities_admin_id_only_for_admin",
        "quotation_activities",
        type_="check",
    )
    op.create_check_constraint(
        "ck_quotation_activities_admin_id_only_for_admin",
        "quotation_activities",
        "actor_type = 'admin' OR actor_admin_id IS NULL",
    )

    op.drop_constraint(
        "quotation_activity_actor_type",
        "quotation_activities",
        type_="check",
    )
    op.create_check_constraint(
        "quotation_activity_actor_type",
        "quotation_activities",
        "actor_type IN ('admin', 'customer', 'system')",
    )

    op.drop_constraint(
        "fk_quotations_current_version_id",
        "quotations",
        type_="foreignkey",
    )
    op.create_foreign_key(
        op.f("fk_quotations_current_version_id"),
        "quotations",
        "quotation_versions",
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
    )