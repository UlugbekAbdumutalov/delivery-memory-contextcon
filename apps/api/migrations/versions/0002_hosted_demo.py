"""Bounded, expiring visitor sandboxes and durable fictional source bytes."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'

def upgrade():
    op.create_table('demo_sandboxes', sa.Column('id', sa.String(), primary_key=True), sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_demo_sandboxes_expires_at', 'demo_sandboxes', ['expires_at'])
    op.create_table('private_objects', sa.Column('id', sa.String(), primary_key=True), sa.Column('workspace_id', sa.String(), nullable=False), sa.Column('content', sa.LargeBinary(), nullable=False))
    op.create_index('ix_private_objects_workspace_id', 'private_objects', ['workspace_id'])

def downgrade():
    op.drop_table('private_objects')
    op.drop_table('demo_sandboxes')
