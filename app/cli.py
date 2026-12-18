import argparse
import logging
import sys

from app.core.config import TECNOLOGIAS_PREDETERMINADAS, settings
from app.main import etl as etl_main
from app.scraper.extractor import obtener_html_renderizado
from app.scraper.remoteok import parsear_remoteok
from app.services.normalizer import procesar_tecnologias
from app.services.repository import guardar_ofertas_en_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def scrape_tecnologia(tecnologia: str) -> dict[str, object]:
    """
    Ejecuta el scraping para una tecnología específica en RemoteOK.

    **Args**:
        tecnologia (str): La tecnología a buscar (ej. "python", "javascript").

    **Returns**:
        dict: Resultado con éxito, insertados y mensaje.
    """
    url = f"{settings.REMOTEOK_BASE_URL}/remote-{tecnologia}-jobs"

    logger.info("=== Iniciando scrape para tecnología: %s ===", tecnologia)
    logger.info("URL: %s", url)

    try:
        html = obtener_html_renderizado(url)
        ofertas = parsear_remoteok(html)

        if not ofertas:
            logger.warning("No se encontraron ofertas para %s", tecnologia)
            return {
                "exito": True,
                "insertados": 0,
                "mensaje": f"No se encontraron ofertas para {tecnologia}",
            }

        logger.info("Ofertas parseadas: %d", len(ofertas))

        # Normalizar tecnologías para cada oferta
        for oferta in ofertas:
            oferta.tecnologias_normalizadas = procesar_tecnologias(
                oferta.tecnologias_raw
            )

        resultado = guardar_ofertas_en_db(ofertas)
        logger.info("Resultado para %s: %s", tecnologia, resultado["mensaje"])
        return resultado

    except Exception as e:  # noqa: BLE001 - aislamos fallo por tecnología
        logger.error("Error en scrape para %s: %s", tecnologia, e)
        return {"exito": False, "insertados": 0, "mensaje": f"Error: {e!s}"}


def scrape_todas() -> dict[str, object]:
    """
    Ejecuta el scraping para todas las tecnologías predefinidas.

    **Returns**:
        dict: Resumen consolidado.
    """
    logger.info("=== Iniciando scrape para TODAS las tecnologías ===")
    logger.info("Tecnologías: %s", TECNOLOGIAS_PREDETERMINADAS)

    total_insertados = 0
    resultados = []

    for tech in TECNOLOGIAS_PREDETERMINADAS:
        resultado = scrape_tecnologia(tech)
        resultados.append({"tecnologia": tech, **resultado})
        total_insertados += int(resultado.get("insertados", 0))  # type: ignore

    exitos = sum(1 for r in resultados if r["exito"])
    logger.info(
        "=== Scrape completado: %d/%d tecnologías exitosas, %d ofertas totales insertadas ===",
        exitos,
        len(TECNOLOGIAS_PREDETERMINADAS),
        total_insertados,
    )

    return {
        "exito": True,
        "tecnologias_procesadas": len(TECNOLOGIAS_PREDETERMINADAS),
        "tecnologias_exitosas": exitos,
        "total_insertados": total_insertados,
        "detalle": resultados,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Tech Job Reporter — ETL pipeline con scraper integrado",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Comandos disponibles:
  scrape     Ejecuta el scraper para tecnologías específicas
  etl        Ejecuta el pipeline ETL (reporte diario)
  full       Ejecuta scrape + etl en secuencia

Ejemplos:
  uv run python -m app.main scrape --tecnologia python
  uv run python -m app.main scrape --tecnologia python --tecnologia javascript
  uv run python -m app.main scrape --todas
  uv run python -m app.main etl
  uv run python -m app.main full
        """,
    )

    subparsers = parser.add_subparsers(
        dest="comando", required=True, help="Subcomando a ejecutar"
    )

    # Subcomando: scrape
    scrape_parser = subparsers.add_parser(
        "scrape", help="Ejecuta el scraper de RemoteOK"
    )
    scrape_parser.add_argument(
        "--tecnologia",
        "-t",
        action="append",
        help="Tecnología a scrapear (se puede repetir). Ej: -t python -t javascript",
    )
    scrape_parser.add_argument(
        "--todas",
        action="store_true",
        help=f"Scrapear todas las tecnologías predefinidas: {', '.join(TECNOLOGIAS_PREDETERMINADAS)}",
    )

    # Subcomando: etl
    subparsers.add_parser(
        "etl", help="Ejecuta el pipeline ETL completo (reporte diario)"
    )

    # Subcomando: full
    subparsers.add_parser("full", help="Ejecuta scrape (--todas) seguido de etl")

    args = parser.parse_args()

    if args.comando == "scrape":
        if args.todas:
            resultado = scrape_todas()
            if not resultado["exito"]:
                sys.exit(1)
        elif args.tecnologia:
            total_insertados = 0
            for tech in args.tecnologia:
                resultado = scrape_tecnologia(tech)
                total_insertados += int(resultado.get("insertados", 0))  # type: ignore
                if not resultado["exito"]:
                    sys.exit(1)
            logger.info("Total ofertas insertadas: %d", total_insertados)
        else:
            parser.error("Debe especificar --tecnologia o --todas")

    elif args.comando == "etl":
        etl_main()

    elif args.comando == "full":
        logger.info("=== MODO FULL: scrape --todas + etl ===")
        resultado = scrape_todas()
        if not resultado["exito"]:
            sys.exit(1)
        logger.info("=== Iniciando ETL ===")
        etl_main()


if __name__ == "__main__":
    main()
