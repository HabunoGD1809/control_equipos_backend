from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.api.routes.reservas import cancel_reserva_propia, check_in_out_reserva
from app.core.equipment_states import EquipmentStateCode
from app.db.session import SessionLocal
from app.models import Equipo, EstadoEquipo, ReservaEquipo, Rol, Usuario
from app.schemas.enums import EstadoReservaEnum
from app.schemas.reserva_equipo import ReservaEquipoCheckInOut


def test_cancellation_reloads_reservation_after_checkout():
    now = datetime.now(timezone.utc)
    identifier = uuid4()
    with SessionLocal.begin() as db:
        role = db.scalar(select(Rol).where(Rol.nombre == "admin"))
        user = Usuario(nombre_usuario=f"reservation_{identifier.hex}", hashed_password="test-only", rol_id=role.id)
        available = db.scalar(select(EstadoEquipo).where(EstadoEquipo.codigo == EquipmentStateCode.AVAILABLE))
        equipment = Equipo(nombre="Reservation test", numero_serie=str(identifier), estado_id=available.id)
        db.add_all([user, equipment])
        db.flush()
        reservation = ReservaEquipo(
            equipo_id=equipment.id,
            usuario_solicitante_id=user.id,
            fecha_hora_inicio=now,
            fecha_hora_fin=now + timedelta(hours=1),
            estado=EstadoReservaEnum.CONFIRMADA.value,
        )
        db.add(reservation)
        db.flush()
        reservation_id, user_id, equipment_id = reservation.id, user.id, equipment.id

    try:
        with SessionLocal() as cancellation, SessionLocal() as checkout:
            stale = cancellation.get(ReservaEquipo, reservation_id)
            assert stale.estado == EstadoReservaEnum.CONFIRMADA.value

            check_in_out_reserva(
                db=checkout, reserva_id=reservation_id,
                check_data=ReservaEquipoCheckInOut(check_out_time=now),
                current_user=checkout.get(Usuario, user_id),
            )
            with pytest.raises(HTTPException) as error:
                cancel_reserva_propia(
                    db=cancellation, reserva_id=reservation_id, current_user=cancellation.get(Usuario, user_id),
                )
            assert error.value.status_code == 409
            assert "Solo puede cancelar" in error.value.detail
            assert stale.estado == EstadoReservaEnum.EN_CURSO.value
    finally:
        with SessionLocal.begin() as db:
            db.delete(db.get(ReservaEquipo, reservation_id))
            db.delete(db.get(Equipo, equipment_id))
            db.delete(db.get(Usuario, user_id))
