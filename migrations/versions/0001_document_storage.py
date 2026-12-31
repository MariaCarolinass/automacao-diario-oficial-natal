"""Adopt the legacy schema and track official PDF storage."""

import sqlalchemy as sa
from alembic import op


revision = "0001_document_storage"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if not sa.inspect(connection).has_table("dom_files"):
        op.create_table(
            "dom_files",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("title", sa.String(), nullable=False),
            sa.Column("url", sa.String(), nullable=False),
            sa.Column("publication_month", sa.Integer(), nullable=False),
            sa.Column("publication_year", sa.Integer(), nullable=False),
            sa.Column("uploaded_at", sa.Date(), server_default=sa.func.current_date()),
        )
        op.create_index("ix_dom_files_id", "dom_files", ["id"])

    op.add_column("dom_files", sa.Column("source_url", sa.String(2048)))
    op.add_column("dom_files", sa.Column("status", sa.String(16), server_default="legacy", nullable=False))
    op.add_column("dom_files", sa.Column("storage_key", sa.String(128)))
    op.add_column("dom_files", sa.Column("sha256", sa.String(64)))
    op.add_column("dom_files", sa.Column("file_size_bytes", sa.BigInteger()))
    op.add_column("dom_files", sa.Column("fetched_at", sa.DateTime(timezone=True)))
    op.add_column("dom_files", sa.Column("last_error", sa.String(240)))
    op.add_column("dom_files", sa.Column("etag", sa.String(512)))
    op.add_column("dom_files", sa.Column("last_modified", sa.String(128)))

    # DOM-02 stored canonical HTTPS URLs. Preserve every legacy row and use the
    # earliest ID as the official representative when those URLs repeat.
    connection.execute(sa.text("""
        WITH official AS (
            SELECT DISTINCT ON (url) id, url
            FROM dom_files
            WHERE url ~ '^https://(www[.])?natal[.]rn[.]gov[.]br/[^?#]*[.][pP][dD][fF]([?][^#]*)?$'
              AND octet_length(url) <= 2048
            ORDER BY url, id
        )
        UPDATE dom_files AS document
        SET source_url = official.url, status = 'discovered'
        FROM official
        WHERE document.id = official.id
    """))
    op.create_unique_constraint("uq_dom_files_source_url", "dom_files", ["source_url"])

    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("publication_month", sa.Integer(), nullable=False),
        sa.Column("publication_year", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("discovered_count", sa.Integer(), nullable=False),
        sa.Column("downloaded_count", sa.Integer(), nullable=False),
        sa.Column("skipped_count", sa.Integer(), nullable=False),
        sa.Column("failed_count", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(240)),
    )


def downgrade():
    raise RuntimeError("Downgrade indisponível porque removeria metadados e histórico de ingestão.")
