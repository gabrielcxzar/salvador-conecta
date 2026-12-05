"""Temporalidade, frota e dados territoriais.

Revision ID: b730e4d9
Revises: a736e3b03085
"""
from alembic import op
import sqlalchemy as sa
revision='b730e4d9'
down_revision='a736e3b03085'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('occurrences',sa.Column('location_verified',sa.Boolean(),nullable=False,server_default=sa.false()))
    op.add_column('jobs',sa.Column('completed_at',sa.DateTime(timezone=True),nullable=True))
    op.add_column('jobs',sa.Column('media_kind',sa.String(),nullable=True))
    for name,typ in [('captured_at',sa.DateTime(timezone=True)),('uploaded_at',sa.DateTime(timezone=True)),('processed_at',sa.DateTime(timezone=True)),('validated_at',sa.DateTime(timezone=True)),('purpose',sa.String()),('frame_offset_seconds',sa.Float())]:op.add_column('evidence',sa.Column(name,typ,nullable=True))
    op.create_table('videos',sa.Column('id',sa.String(),primary_key=True),sa.Column('job_id',sa.String(),sa.ForeignKey('jobs.id'),nullable=False,unique=True),sa.Column('path',sa.String(),nullable=False),sa.Column('duration',sa.Float(),nullable=False),sa.Column('route',sa.JSON(),nullable=False),sa.Column('route_origin',sa.String(),nullable=False),sa.Column('interval_seconds',sa.Float(),nullable=False),sa.Column('max_frames',sa.Integer(),nullable=False),sa.Column('frames_done',sa.Integer(),nullable=False),sa.Column('frames_total',sa.Integer(),nullable=False),sa.Column('frames',sa.JSON(),nullable=False))
    op.create_table('sectors',sa.Column('id',sa.String(),primary_key=True),sa.Column('municipality_code',sa.String(),nullable=False),sa.Column('neighborhood',sa.String()),sa.Column('situation',sa.String()),sa.Column('geometry',sa.JSON(),nullable=False),sa.Column('min_lon',sa.Float(),nullable=False),sa.Column('min_lat',sa.Float(),nullable=False),sa.Column('max_lon',sa.Float(),nullable=False),sa.Column('max_lat',sa.Float(),nullable=False))
    op.create_table('sector_indicators',sa.Column('sector_id',sa.String(),sa.ForeignKey('sectors.id'),primary_key=True),sa.Column('income_mean',sa.Float()),sa.Column('income_median',sa.Float()),sa.Column('urban_households',sa.Integer()),sa.Column('unpaved_households',sa.Integer()))
def downgrade():
    op.drop_table('sector_indicators');op.drop_table('sectors');op.drop_table('videos')
    for name in ['frame_offset_seconds','purpose','validated_at','processed_at','uploaded_at','captured_at']:op.drop_column('evidence',name)
    op.drop_column('jobs','media_kind');op.drop_column('jobs','completed_at');op.drop_column('occurrences','location_verified')
