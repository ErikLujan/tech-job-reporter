import logging

from playwright.sync_api import sync_playwright

from app.core.config import settings

logger = logging.getLogger(__name__)


def obtener_html_renderizado(url: str) -> str:
    """
    Navega a una URL específica y extrae su HTML renderizado.

    Utiliza Playwright para abrir un navegador Chromium en modo headless,
    espera a que la red esté inactiva (asegurando que el contenido dinámico
    con JavaScript se haya cargado) y retorna el código fuente de la página.

    **Args**:
        url (str): La dirección web del portal de empleos a scrapear.

    **Returns**:
        str: El contenido HTML completo y renderizado de la página.

    **Raises**:
        Exception: Si ocurre un error al intentar acceder a la página o
                si el tiempo de espera (timeout) se agota.
    """

    timeout_ms = settings.SCRAPER_TIMEOUT_SECONDS * 1000

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=settings.PLAYWRIGHT_HEADLESS)
        page = browser.new_page()

        try:
            logger.info(
                "Navegando a %s (timeout=%ds, headless=%s)",
                url,
                settings.SCRAPER_TIMEOUT_SECONDS,
                settings.PLAYWRIGHT_HEADLESS,
            )
            page.goto(url, timeout=timeout_ms)

            page.wait_for_load_state("networkidle", timeout=timeout_ms)

            html_content = page.content()

            logger.info("HTML obtenido exitosamente (%d caracteres)", len(html_content))
            return html_content

        except Exception as e:
            logger.error("Error al scrapear %s: %s", url, e)
            raise

        finally:
            browser.close()
