import logging
from typing import cast

import pandas as pd

from app.core.config import DREAM_JOBS_LIMIT, TOP_TECHNOLOGIES_LIMIT

logger = logging.getLogger(__name__)


class DataAnalyzer:
    """
    Servicio encargado de procesar los datos crudos extraídos de la base de datos
    utilizando Pandas para generar estadísticas y resúmenes estructurados.
    """

    def generar_estadisticas(
        self, datos_crudos: list[dict[str, object]], patron_busqueda: str | list[str]
    ) -> dict[str, object]:
        """
        Toma una lista de ofertas laborales y calcula métricas clave,
        además de filtrar las ofertas destacadas (Dream Jobs).

        **Args:**
        - **datos_crudos** (list[dict]): Los datos tal cual vienen de Supabase.

        **Returns:**
        - **dict**: Un diccionario con el total de ofertas, top de tecnologías, ofertas destacadas y un flag booleano.
        """
        if not datos_crudos:
            logger.warning("No hay datos para analizar esta semana.")
            return {
                "total_ofertas": 0,
                "top_tecnologias": [],
                "dream_jobs": [],
                "hay_datos": False,
            }

        try:
            df = pd.DataFrame(datos_crudos)
            total_ofertas = len(df)

            # --- Motor de búsqueda de Dream Jobs ---
            # patron_busqueda puede ser str o list; si es lista, unir con '|' para regex OR
            if isinstance(patron_busqueda, list):
                patron_regex = " | ".join(str(p) for p in patron_busqueda if p)
            else:
                patron_regex = str(patron_busqueda)

            mask_dream = df["titulo"].str.contains(patron_regex, case=False, na=False)
            df_dream_jobs = df[mask_dream].head(DREAM_JOBS_LIMIT)

            dream_jobs = (
                df_dream_jobs[["titulo", "empresa", "enlace", "salario"]]
                .fillna("No especificado")
                .to_dict("records")
            )
            logger.info(f"Se encontraron {len(dream_jobs)} Dream Jobs destacados.")

            # Limpieza y preparación para el Top de tecnologías
            df["tecnologias_normalizadas"] = df["tecnologias_normalizadas"].apply(
                lambda x: x if isinstance(x, list) else []
            )

            df_techs = df.explode("tecnologias_normalizadas")
            df_techs = df_techs.dropna(subset=["tecnologias_normalizadas"])
            df_techs = df_techs[
                df_techs["tecnologias_normalizadas"].str.strip().astype(bool)
            ]

            top_10 = (
                df_techs["tecnologias_normalizadas"]
                .value_counts()
                .head(TOP_TECHNOLOGIES_LIMIT)
            )

            top_tecnologias = [
                {"nombre": cast(str, nombre).upper(), "cantidad": int(cantidad)}
                for nombre, cantidad in top_10.items()
            ]

            logger.info(f"Análisis completado: {total_ofertas} ofertas procesadas.")

            return {
                "total_ofertas": total_ofertas,
                "top_tecnologias": top_tecnologias,
                "dream_jobs": dream_jobs,
                "hay_datos": True,
            }

        except Exception as e:  # noqa: BLE001 — degradación elegante: devuelve resultado vacío ante cualquier error
            logger.error("Error crítico al procesar los datos con Pandas: %s", e)
            return {
                "total_ofertas": 0,
                "top_tecnologias": [],
                "dream_jobs": [],
                "hay_datos": False,
            }
