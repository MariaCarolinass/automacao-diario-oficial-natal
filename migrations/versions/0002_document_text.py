"""Store extracted pages and deterministic document chunks."""

import sqlalchemy as sa
from alembic import op


revision = "0002_document_text"
down_revision = "0001_document_storage"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "dom_files",
        sa.Column("extraction_status", sa.String(16), server_default="pending", nullable=False),
    )
    op.add_column("dom_files", sa.Column("extraction_error", sa.String(64)))
    op.add_column("dom_files", sa.Column("extraction_version", sa.String(40)))
    op.add_column("dom_files", sa.Column("extracted_at", sa.DateTime(timezone=True)))
    op.add_column("dom_files", sa.Column("page_count", sa.Integer()))

    op.create_table(
        "document_pages",
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("dom_files.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("page_number", sa.Integer(), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("extraction_status", sa.String(16), nullable=False),
    )
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.String(160), primary_key=True),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id", "page_number"],
            ["document_pages.document_id", "document_pages.page_number"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("document_id", "page_number", "position", name="uq_document_chunk_position"),
    )


def downgrade():
    raise RuntimeError("Downgrade indisponível porque removeria páginas e segmentos persistidos.")
