
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'jobs',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('root_url', sa.String(length=2048), nullable=False),
        sa.Column('status', sa.String(length=32), server_default='queued', nullable=False),
        sa.Column('max_depth', sa.Integer(), server_default='2', nullable=False),
        sa.Column('pages_crawled', sa.Integer(), server_default='0', nullable=False),
        sa.Column('error_log', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_jobs_status', 'jobs', ['status'])

    op.create_table(
        'pages',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('job_id', UUID(as_uuid=True), sa.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('url', sa.String(length=2048), nullable=False, unique=True),
        sa.Column('title', sa.String(length=1024), nullable=True),
        sa.Column('content', sa.Text(), nullable=True),
        sa.Column('status_code', sa.Integer(), server_default='200', nullable=False),
        sa.Column('crawled_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_pages_job_id', 'pages', ['job_id'])
    op.create_index('ix_pages_url', 'pages', ['url'], unique=True)

    op.create_table(
        'links',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('source_page_id', UUID(as_uuid=True), sa.ForeignKey('pages.id', ondelete='CASCADE'), nullable=False),
        sa.Column('target_url', sa.String(length=2048), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_links_source_page_id', 'links', ['source_page_id'])
    op.create_index('ix_links_target_url', 'links', ['target_url'])


def downgrade() -> None:
    op.drop_table('links')
    op.drop_table('pages')
    op.drop_table('jobs')
