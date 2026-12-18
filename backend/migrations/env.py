from alembic import context
from sqlalchemy import create_engine

from backend.config import DATA_DIR, DATABASE_URL
from backend.models import Base


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


existing = context.config.attributes.get("connection")
if existing is not None:
    migrate(existing)
else:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    engine = create_engine(DATABASE_URL, hide_parameters=True)
    with engine.connect() as connection:
        migrate(connection)
    engine.dispose()
