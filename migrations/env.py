from alembic import context
from sqlalchemy import text

from app.db import Base, engine

LOCK_ID = 727_001  # arbitrary, only has to be the same for every instance

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        if connection.dialect.name == "postgresql":
            # If several containers start at once, they migrate one at a time.
            connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": LOCK_ID})
        context.run_migrations()
