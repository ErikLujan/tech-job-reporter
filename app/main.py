import logging
import os
import sys
import uuid as _uuid
from typing import cast

from app.core.config import DIAS_VENTANA_REPORTE
from app.services.ai_client import AIClient
from app.services.analyzer import DataAnalyzer
from app.services.db_client import DatabaseClient
from app.services.email_sender import EmailSender
from app.services.pdf_generator import PDFGenerator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def _has_subcommand() -> bool:
    """Verifica si se pasó un subcomando (scrape, etl, full)."""
    return len(sys.argv) > 1 and sys.argv[1] in {"scrape", "etl", "full"}


def etl() -> None:
    """
    Función orquestadora del pipeline ETL diario con idempotencia.

    Flujo:
    1. Extrae ofertas no reportadas (ventana DIAS_VENTANA_REPORTE).
    2. Obtiene suscriptores activos.
    3. Por cada suscriptor: analiza, genera PDF, envía email.
    4. Guarda estadísticas diarias UNA sola vez (no por suscriptor).
    5. Marca ofertas como reportadas para evitar reenvíos.
    """
    logger.info("Iniciando el pipeline ETL diario de Tech Job Reporter...")

    try:
        db_client = DatabaseClient()
        analyzer = DataAnalyzer()
        pdf_generator = PDFGenerator()
        email_sender = EmailSender()
        ai_client = AIClient()  # usado para generar_resumen por suscriptor

        # --- Paso 1: Extraer ofertas no reportadas ---
        logger.info("--- PASO 1: Extrayendo ofertas no reportadas ---")
        dias_ventana = int(DIAS_VENTANA_REPORTE)
        datos_crudos = db_client.obtener_ofertas_no_reportadas(dias=dias_ventana)

        if not datos_crudos:
            logger.warning("No hay ofertas nuevas no reportadas. Abortando ejecución.")
            return

        logger.info(
            "Se encontraron %s ofertas no reportadas para procesar.", len(datos_crudos)
        )

        logger.info(
            "Se encontraron %s ofertas no reportadas para procesar.",
            len(datos_crudos),
        )

        # --- Paso 2: Obtener suscriptores activos ---
        logger.info("--- PASO 2: Obteniendo lista de suscriptores activos ---")
        suscriptores = db_client.obtener_suscriptores()

        if not suscriptores:
            logger.warning(
                "No hay suscriptores activos para enviar reportes. Abortando ejecución."
            )
            return

        logger.info("Se encontraron %s suscriptores activos.", len(suscriptores))

        # --- Paso 3: Procesar cada suscriptor ---
        datos_analizados_por_suscriptor: list[dict[str, object]] = []
        ids_ofertas_usadas: set[str] = set()
        resend_ids: list[str] = []

        # Mapeo enlace -> id real (UUID) desde datos_crudos para marcar ofertas reportadas
        enlace_a_id: dict[str, str] = {}
        for oferta in datos_crudos:
            enlace = oferta.get("enlace")
            oid = oferta.get("id")
            if enlace and oid:
                enlace_a_id[str(enlace)] = str(oid)

        for usuario in suscriptores:
            email = str(usuario["email"])
            nombre = str(usuario["nombre"])
            pref_raw = usuario["preferencias_busqueda"]
            # preferencias_busqueda ahora es text[]; si es lista, unir con ' | ' para regex
            if isinstance(pref_raw, list):
                preferencias = " | ".join(str(p) for p in pref_raw if p)
            else:
                preferencias = str(pref_raw)

            logger.info("\n--- Procesando reporte para: %s (%s) ---", nombre, email)
            ruta_pdf: str | None = None

            try:
                logger.info("  -> Analizando datos según preferencias...")
                datos_analizados = analyzer.generar_estadisticas(
                    datos_crudos, patron_busqueda=preferencias
                )

                if not datos_analizados.get("hay_datos"):
                    logger.info("  No hay datos relevantes para %s. Salteando.", nombre)
                    continue

                datos_analizados_por_suscriptor.append(datos_analizados)

                # Recolectar IDs de ofertas usadas en los dream_jobs de este suscriptor
                dream_jobs_raw = cast(
                    list[dict[str, object]], datos_analizados.get("dream_jobs") or []
                )
                for job in dream_jobs_raw:
                    enlace = job.get("enlace")
                    if enlace and enlace in enlace_a_id:
                        ids_ofertas_usadas.add(enlace_a_id[enlace])

                logger.info("  -> Consultando a la IA de Gemini...")
                resumen_ia = ai_client.generar_resumen(datos_analizados)
                datos_analizados["ai_summary"] = resumen_ia

                logger.info(
                    "  -> Generando reporte PDF (ofertas: %d)...", len(datos_crudos)
                )
                ruta_pdf = pdf_generator.generar_reporte(datos_analizados)

                if ruta_pdf:
                    logger.info("  PDF generado correctamente: %s", ruta_pdf)
                else:
                    logger.warning(
                        "  No se generó PDF (datos insuficientes o error en generación)"
                    )

                logger.info("  -> Enviando correo personalizado...")
                email_sender.enviar_reporte(
                    datos_analisis=datos_analizados,
                    destinatario=email,
                    nombre_usuario=nombre,
                    ruta_pdf=ruta_pdf,
                    preferencias_busqueda=preferencias,
                )
                resend_ids.append(email)
                if ruta_pdf:
                    logger.info("  Email enviado a %s (con PDF adjunto)", email)
                else:
                    logger.info("  Email enviado a %s (sin PDF adjunto)", email)

            except Exception:
                logger.exception("  Fallo aislado al procesar al usuario %s", nombre)
                continue

            finally:
                if ruta_pdf and os.path.exists(ruta_pdf):
                    try:
                        os.remove(ruta_pdf)
                    except OSError as e:
                        logger.warning(
                            "  No se pudo eliminar el PDF temporal %s: %s",
                            ruta_pdf,
                            e,
                        )

        # --- Paso 4: Guardar estadísticas diarias UNA sola vez ---
        if datos_analizados_por_suscriptor:
            # Usamos el primer análisis como base para top_tecnologias (es global)
            datos_agregados = dict(datos_analizados_por_suscriptor[0])
            datos_agregados["total_ofertas"] = len(datos_crudos)
            db_client.guardar_estadisticas_diarias(datos_agregados)
            logger.info("Estadísticas diarias guardadas (una fila por corrida).")

        # --- Paso 5: Marcar ofertas como reportadas ---
        oferta_ids_uuid: list[_uuid.UUID] = []
        for oid_str in ids_ofertas_usadas:
            try:
                oferta_ids_uuid.append(_uuid.UUID(oid_str))
            except (ValueError, AttributeError):
                logger.warning("ID de oferta no es UUID válido: %s", oid_str)

        if oferta_ids_uuid:
            db_client.marcar_ofertas_reportadas(oferta_ids_uuid)
            logger.info("%s ofertas marcadas como reportadas.", len(oferta_ids_uuid))

        logger.info(
            "\nPipeline diario ejecutado con éxito. Emails enviados: %d",
            len(resend_ids),
        )

    except Exception as e:
        logger.critical("El pipeline falló catastróficamente: %s", e, exc_info=True)
        sys.exit(1)


def main() -> None:
    """
    Punto de entrada. Si se pasa un subcomando, delega al CLI.
    Si no, ejecuta el ETL diario (compatibilidad con GitHub Actions).
    """
    if _has_subcommand():
        from app.cli import main as cli_main

        cli_main()
    else:
        etl()


if __name__ == "__main__":
    main()
