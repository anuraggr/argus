
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '002_add_fts_index'
down_revision: Union[str, None] = '001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_pages_fts ON pages USING gin(
            to_tsvector('english', coalesce(title, '') || ' ' || coalesce(content, ''))
        );
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_pages_fts;")
