from pydantic import BaseModel, Field


class OfertaLaboral(BaseModel):
    """
    Modelo de datos que representa una oferta laboral extraída.

    Utiliza Pydantic para validar y esquematizar la información obtenida
    por el scraper antes de procesarla o guardarla en la base de datos.
    """

    titulo: str = Field(..., description="El título del puesto")
    empresa: str = Field(..., description="Nombre de la empresa que publica la oferta")
    enlace: str = Field(
        ..., description="URL directa a la publicación de la oferta laboral"
    )
    tecnologias_raw: list[str] = Field(
        default_factory=list,
        description="Lista de tecnologías tal como aparecen en la oferta",
    )
    tecnologias_normalizadas: list[str] = Field(
        default_factory=list,
        description="Lista de tecnologías limpias y estandarizadas",
    )
    salario: str | None = Field(
        None, description="Rango salarial ofrecido, solo si está disponible"
    )
