import os
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv
load_dotenv()
DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./salvador.db')
engine = create_engine(DATABASE_URL, connect_args={'check_same_thread': False} if DATABASE_URL.startswith('sqlite') else {})
if DATABASE_URL.startswith('sqlite'):
    @event.listens_for(engine, 'connect')
    def sqlite_foreign_keys(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
Session = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()

def upgrade_existing_sqlite():
    """Add nullable columns to legacy local databases without rebuilding tables."""
    if engine.dialect.name != 'sqlite': return
    additions={'occurrences':{'location_verified':'BOOLEAN NOT NULL DEFAULT 0'},'jobs':{'completed_at':'DATETIME','media_kind':'VARCHAR'},'evidence':{'captured_at':'DATETIME','uploaded_at':'DATETIME','processed_at':'DATETIME','validated_at':'DATETIME','purpose':'VARCHAR','frame_offset_seconds':'FLOAT'},'videos':{'media_source':'VARCHAR','route_method':'VARCHAR','purpose':'VARCHAR'}}
    with engine.begin() as conn:
        inspector=inspect(conn)
        for table, columns in additions.items():
            if not inspector.has_table(table): continue
            existing={c['name'] for c in inspector.get_columns(table)}
            for name, sql_type in columns.items():
                if name not in existing: conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {sql_type}'))
