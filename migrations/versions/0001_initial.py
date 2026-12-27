"""Initial schema: organizations, users, templates, agreements, signing, audit.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-27
"""
from alembic import op
import sqlalchemy as sa

from backend.schema import INDEXES, TABLES

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

TYPE_MAP = {
    "str": sa.String(500),
    "text": sa.Text(),
    "int": sa.Integer(),
    "float": sa.Float(),
    "bool": sa.Boolean(),
    "dt": sa.DateTime(timezone=True),
    "json": sa.JSON(),
}


def upgrade() -> None:
    for table, columns in TABLES.items():
        definitions = [sa.Column("id", sa.String(36), primary_key=True)]
        for name, typ, fk, unique in columns:
            args = []
            if fk:
                args.append(sa.ForeignKey(fk, ondelete="RESTRICT"))
            definitions.append(sa.Column(name, TYPE_MAP[typ], *args, unique=unique, nullable=True))
        op.create_table(table, *definitions)
    for table, cols in INDEXES:
        op.create_index("idx_" + table + "_" + "_".join(cols), table, cols)


def downgrade() -> None:
    for table, cols in reversed(INDEXES):
        op.drop_index("idx_" + table + "_" + "_".join(cols), table_name=table)
    for table in reversed(list(TABLES.keys())):
        op.drop_table(table)
