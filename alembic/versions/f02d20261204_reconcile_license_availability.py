"""Reconcile license availability with current assignments."""

from alembic import op

revision = "f02d20261204"
down_revision = "f01d20261014"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        WITH usage AS (
            SELECT l.id, l.cantidad_total - count(a.id) AS available
            FROM control_equipos.licencias_software AS l
            LEFT JOIN control_equipos.asignaciones_licencia AS a ON a.licencia_id = l.id
            GROUP BY l.id
        )
        UPDATE control_equipos.licencias_software AS l
        SET cantidad_disponible = usage.available
        FROM usage
        WHERE l.id = usage.id
          AND usage.available >= 0
          AND l.cantidad_disponible <> usage.available
    """)


def downgrade():
    # The corrected balance is valid data and can be kept on downgrade.
    pass
