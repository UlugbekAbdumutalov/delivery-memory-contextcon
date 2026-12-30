"""Initial authoritative registry, immutable snapshots, audit and durable queue."""
from alembic import op
import sqlalchemy as sa
revision='0001'
down_revision=None

def upgrade():
    op.create_table('cases',sa.Column('id',sa.String(),primary_key=True),sa.Column('workspace_id',sa.String(),nullable=False),sa.Column('revision',sa.Integer(),nullable=False),sa.Column('data',sa.JSON(),nullable=False),sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False))
    op.create_table('sources',sa.Column('id',sa.String(),primary_key=True),sa.Column('workspace_id',sa.String(),nullable=False),sa.Column('case_id',sa.String(),nullable=False),sa.Column('digest',sa.String(),nullable=False),sa.Column('filename',sa.String(),nullable=False),sa.Column('mime',sa.String(),nullable=False),sa.Column('storage_key',sa.String(),nullable=False),sa.Column('data',sa.JSON(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),sa.UniqueConstraint('case_id','digest',name='uq_source_case_digest'))
    op.create_table('facts',sa.Column('id',sa.String(),primary_key=True),sa.Column('workspace_id',sa.String(),nullable=False),sa.Column('revision',sa.Integer(),nullable=False),sa.Column('status',sa.String(),nullable=False),sa.Column('data',sa.JSON(),nullable=False))
    op.create_table('snapshots',sa.Column('id',sa.String(),primary_key=True),sa.Column('workspace_id',sa.String(),nullable=False),sa.Column('case_id',sa.String(),nullable=False),sa.Column('revision',sa.Integer(),nullable=False),sa.Column('data',sa.JSON(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),sa.UniqueConstraint('case_id','revision',name='uq_snapshot_case_revision'))
    op.create_table('audit_events',sa.Column('id',sa.String(),primary_key=True),sa.Column('workspace_id',sa.String(),nullable=False),sa.Column('case_id',sa.String(),nullable=False),sa.Column('operation_id',sa.String(),nullable=False,unique=True),sa.Column('data',sa.JSON(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_table('jobs',sa.Column('id',sa.String(),primary_key=True),sa.Column('workspace_id',sa.String(),nullable=False),sa.Column('case_id',sa.String(),nullable=False),sa.Column('operation_id',sa.String(),nullable=False,unique=True),sa.Column('kind',sa.String(),nullable=False),sa.Column('status',sa.String(),nullable=False),sa.Column('attempts',sa.Integer(),nullable=False),sa.Column('available_at',sa.DateTime(timezone=True),nullable=False),sa.Column('lease_until',sa.DateTime(timezone=True),nullable=True),sa.Column('data',sa.JSON(),nullable=False))
    op.create_table('fixture_context',sa.Column('id',sa.String(),primary_key=True),sa.Column('workspace_id',sa.String(),nullable=False),sa.Column('data',sa.JSON(),nullable=False))
    for table in ('cases','sources','facts','snapshots','audit_events','jobs','fixture_context'):
        op.create_index(f'ix_{table}_workspace_id',table,['workspace_id'])
    for table in ('sources','snapshots','audit_events'):
        op.create_index(f'ix_{table}_case_id',table,['case_id'])
    op.execute("CREATE FUNCTION prevent_snapshot_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Approved snapshots are immutable'; END $$")
    op.execute('CREATE TRIGGER immutable_snapshots BEFORE UPDATE ON snapshots FOR EACH ROW EXECUTE FUNCTION prevent_snapshot_mutation()')

def downgrade():
    op.execute('DROP TRIGGER immutable_snapshots ON snapshots')
    op.execute('DROP FUNCTION prevent_snapshot_mutation()')
    for name in ('fixture_context','jobs','audit_events','snapshots','facts','sources','cases'): op.drop_table(name)
