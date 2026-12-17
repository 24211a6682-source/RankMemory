from alembic import context

from state.database import engine
from state.models import Base


def run(connection=None):
    options = {"connection": connection} if connection is not None else {
        "url": "postgresql+psycopg://", "literal_binds": True}
    context.configure(target_metadata=Base.metadata,
                      version_table_schema="rankmemory" if connection is None or connection.dialect.name == "postgresql" else None, **options)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run()
elif "connection" in context.config.attributes:
    run(context.config.attributes["connection"])
else:
    db = engine(migration=True)
    try:
        with db.connect() as connection:
            run(connection)
    finally:
        db.dispose()
