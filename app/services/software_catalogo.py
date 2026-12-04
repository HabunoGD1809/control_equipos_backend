import logging
from typing import Optional, Union, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import func, or_, select
from fastapi import HTTPException, status

from app.models.software_catalogo import SoftwareCatalogo
from app.schemas.software_catalogo import SoftwareCatalogoCreate, SoftwareCatalogoUpdate

from .base_service import BaseService

logger = logging.getLogger(__name__)


def software_matches(query: str):
    return or_(
        func.concat(SoftwareCatalogo.nombre, " ", SoftwareCatalogo.version).icontains(query, autoescape=True),
        func.concat(SoftwareCatalogo.nombre, " v", SoftwareCatalogo.version).icontains(query, autoescape=True),
    )


class SoftwareCatalogoService(BaseService[SoftwareCatalogo, SoftwareCatalogoCreate, SoftwareCatalogoUpdate]):
    """
    Servicio para gestionar el Catálogo de Software.
    Las operaciones CUD (Create, Update, Delete) heredadas o propias
    NO realizan commit. El commit debe ser manejado en la capa de la ruta.
    """

    def get_multi(
        self, db: Session, *, skip: int = 0, limit: int = 100,
        q: Optional[str] = None, include_inactive: bool = True,
    ) -> list[SoftwareCatalogo]:
        statement = select(self.model)
        if q:
            statement = statement.where(self.model.nombre.icontains(q, autoescape=True))
        if not include_inactive:
            statement = statement.where(self.model.is_active.is_(True))
        return list(db.scalars(statement.order_by(self.model.id).offset(skip).limit(limit)).all())

    def get_by_name_and_version(
        self, db: Session, *, name: str, version: Optional[str] = None
    ) -> Optional[SoftwareCatalogo]:
        """Obtiene un registro del catálogo por nombre y versión."""
        logger.debug(f"Buscando en catálogo de software por nombre='{name}', version='{version}'")
        statement = select(self.model).where(
            self.model.nombre == name,
            self.model.version == version
        )
        result = db.execute(statement)
        return result.scalar_one_or_none()

    def create(self, db: Session, *, obj_in: SoftwareCatalogoCreate) -> SoftwareCatalogo:
        """
        Crea un nuevo registro en el catálogo de software, validando unicidad.
        NO realiza db.commit().
        """
        logger.debug(f"Intentando crear entrada de catálogo SW: Nombre='{obj_in.nombre}', Versión='{obj_in.version}'")
        existing = self.get_by_name_and_version(db, name=obj_in.nombre, version=obj_in.version)
        if existing:
            logger.warning(f"Intento de crear entrada de catálogo SW duplicada: Nombre='{obj_in.nombre}', Versión='{obj_in.version or 'N/A'}'")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Ya existe un software con el nombre '{obj_in.nombre}' y versión '{obj_in.version or 'N/A'}'.",
            )
        
        db_catalogo_entry = super().create(db, obj_in=obj_in)
        logger.info(f"Entrada de catálogo SW '{db_catalogo_entry.nombre} v{db_catalogo_entry.version or 'N/A'}' preparada para ser creada.")
        return db_catalogo_entry

    def update(
        self,
        db: Session,
        *,
        db_obj: SoftwareCatalogo, # Entrada de catálogo existente de la BD
        obj_in: Union[SoftwareCatalogoUpdate, Dict[str, Any]]
    ) -> SoftwareCatalogo:
        """
        Actualiza un registro del catálogo, validando unicidad si cambian nombre/versión.
        NO realiza db.commit(). Llama a super().update() que tampoco lo hace.
        """
        update_data = obj_in if isinstance(obj_in, dict) else obj_in.model_dump(exclude_unset=True)
        catalogo_id = db_obj.id
        logger.debug(f"Intentando actualizar entrada de catálogo SW ID {catalogo_id} con datos: {update_data}")

        # Determinar el nombre y versión finales después de la posible actualización
        new_name = update_data.get("nombre", db_obj.nombre)
        new_version = update_data.get("version", db_obj.version) # Puede ser None

        # Validar unicidad solo si el nombre o la versión realmente van a cambiar a algo que podría existir
        if new_name != db_obj.nombre or new_version != db_obj.version:
            logger.debug(f"Validando nueva combinación nombre/versión: '{new_name}' / '{new_version}' para catálogo ID {catalogo_id}")
            existing = self.get_by_name_and_version(db, name=new_name, version=new_version)
            if existing and existing.id != catalogo_id: # Si existe y no es el mismo objeto
                logger.warning(f"Conflicto al actualizar catálogo SW ID {catalogo_id}. La combinación Nombre='{new_name}', Versión='{new_version or 'N/A'}' ya existe.")
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Ya existe otro software con el nombre '{new_name}' y versión '{new_version or 'N/A'}'.",
                )
        
        # super().update() ya no hace commit.
        updated_db_catalogo = super().update(db, db_obj=db_obj, obj_in=update_data)
        logger.info(f"Entrada de catálogo SW ID {catalogo_id} ('{updated_db_catalogo.nombre} v{updated_db_catalogo.version or 'N/A'}') preparada para ser actualizada.")
        return updated_db_catalogo

software_catalogo_service = SoftwareCatalogoService(SoftwareCatalogo)
