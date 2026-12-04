"""Keep audit partitions aligned with the original Caracas boundaries."""

from alembic import op

revision = "f03d20261204"
down_revision = "f02d20261204"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER FUNCTION control_equipos.gestionar_particiones_audit_log()
        SET timezone TO 'America/Caracas'
    """)
    op.execute("SELECT control_equipos.gestionar_particiones_audit_log()")


def downgrade():
    # The base revision also uses the fixed time zone.
    pass
