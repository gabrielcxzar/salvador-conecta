"""Declaração de origem do conteúdo, método da rota e finalidade em vídeos da frota.

Revision ID: c41f7a2e
Revises: b730e4d9
"""
from alembic import op
import sqlalchemy as sa
revision='c41f7a2e'
down_revision='b730e4d9'
branch_labels=None
depends_on=None
def upgrade():
    # Colunas anuláveis: registros existentes permanecem como "desconhecido".
    for name in ['media_source','route_method','purpose']:op.add_column('videos',sa.Column(name,sa.String(),nullable=True))
def downgrade():
    with op.batch_alter_table('videos') as batch:
        for name in ['purpose','route_method','media_source']:batch.drop_column(name)
