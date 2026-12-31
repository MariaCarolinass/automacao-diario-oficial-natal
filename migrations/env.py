from alembic import context

from api.models import Base


if context.is_offline_mode():
    raise RuntimeError("Esta migração requer acesso ao PostgreSQL para inspecionar o esquema legado.")

def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is None:
    from api.database import engine

    with engine.connect() as connection:
        migrate(connection)
else:
    migrate(connection)
