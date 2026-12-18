import logging

from app.models.job import OfertaLaboral
from app.services.db_client import DatabaseClient

logger = logging.getLogger(__name__)


def guardar_ofertas_en_db(ofertas: list[OfertaLaboral]) -> dict[str, object]:
    """
    Recibe una lista de ofertas laborales y las inserta en la base de datos.

    Convierte los modelos Pydantic a diccionarios y realiza una inserción
    en lote (batch insert) en la tabla 'ofertas_laborales' de Supabase
    usando upsert con on_conflict="enlace" e ignore_duplicates=True.

    **Args**:
        ofertas (List[OfertaLaboral]): Lista de ofertas ya normalizadas.

    **Returns**:
        dict: Un diccionario con el resultado de la operación (éxito y cantidad).
    """

    if not ofertas:
        return {
            "exito": True,
            "insertados": 0,
            "mensaje": "No se recibieron ofertas para guardar.",
        }

    db_client = DatabaseClient()

    datos_a_insertar = []
    for oferta in ofertas:
        datos_a_insertar.append(
            {
                "titulo": oferta.titulo,
                "empresa": oferta.empresa,
                "enlace": oferta.enlace,
                "tecnologias_raw": oferta.tecnologias_raw,
                "tecnologias_normalizadas": oferta.tecnologias_normalizadas,
                "salario": oferta.salario,
            }
        )

    try:
        # Usamos el cliente existente con su lógica de reintentos
        respuesta = (
            db_client.cliente.table("ofertas_laborales")
            .upsert(datos_a_insertar, on_conflict="enlace", ignore_duplicates=True)
            .execute()
        )

        cantidad = len(respuesta.data) if respuesta.data else 0

        if cantidad == 0:
            mensaje_final = "No se insertaron nuevas ofertas (posiblemente ya existían en la base de datos)."
        else:
            mensaje_final = f"{cantidad} ofertas insertadas correctamente."

        logger.info("Resultado upsert: %s", mensaje_final)
        return {"exito": True, "insertados": cantidad, "mensaje": mensaje_final}

    except Exception as e:  # noqa: BLE001 - upsert puede fallar por red/schema
        logger.error("Error al guardar ofertas en la base de datos: %s", e)
        return {
            "exito": False,
            "insertados": 0,
            "mensaje": f"Error al insertar ofertas: {e!s}",
        }
