import base64
import logging

import resend
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailSender:
    """
    Servicio encargado de renderizar plantillas HTML con Jinja2
    y enviar correos electrónicos utilizando la API de Resend.
    """

    def __init__(self) -> None:
        """Inicializa el SDK de Resend y el entorno de plantillas Jinja2."""
        if not settings.RESEND_API_KEY:
            raise ValueError(
                "RESEND_API_KEY es requerido para EmailSender pero no está configurado"
            )
        resend.api_key = settings.RESEND_API_KEY

        self.entorno_jinja = Environment(
            loader=FileSystemLoader("app/templates"),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def enviar_reporte(
        self,
        datos_analisis: dict[str, object],
        destinatario: str,
        nombre_usuario: str,
        ruta_pdf: str | None = None,
        preferencias_busqueda: str | list[str] | None = None,
    ) -> None:
        """
        Toma los datos analizados, renderiza el HTML y dispara el correo al suscriptor.
        Si no hay datos, dispara una alerta de texto plano.

        **Args:**
        - datos_analisis (dict): El diccionario devuelto por DataAnalyzer.
        - destinatario (str): El email del usuario que recibe el reporte.
        - nombre_usuario (str): El nombre del usuario.
        - ruta_pdf (str | None): Ruta local al archivo PDF generado, opcional.
        - preferencias_busqueda (str | list[str] | None): Preferencia(s) de búsqueda del suscriptor, para mostrarla en el reporte.
        """

        if not datos_analisis.get("hay_datos"):
            logger.info(
                "No hay datos para %s. Enviando alerta simple...", nombre_usuario
            )
            self._enviar_alerta_sin_datos(destinatario, nombre_usuario)
            return

        try:
            template = self.entorno_jinja.get_template("email_body.html")
            # Preparar preferencias para el template: si es lista, unir con ', '
            if isinstance(preferencias_busqueda, list):
                pref_display = ", ".join(str(p) for p in preferencias_busqueda if p)
            else:
                pref_display = (
                    str(preferencias_busqueda) if preferencias_busqueda else ""
                )

            html_renderizado = template.render(
                nombre=nombre_usuario,
                total_ofertas=datos_analisis["total_ofertas"],
                top_tecnologias=datos_analisis["top_tecnologias"],
                dream_jobs=datos_analisis.get("dream_jobs", []),
                ai_summary=datos_analisis.get("ai_summary", ""),
                preferencias_busqueda=pref_display,
            )

            parametros_email: dict[str, object] = {
                "from": settings.EMAIL_SENDER,
                "to": [destinatario],
                "subject": f"Tech Job Report para {nombre_usuario}: {datos_analisis['total_ofertas']} nuevas ofertas",
                "html": html_renderizado,
            }

            if ruta_pdf:
                try:
                    with open(ruta_pdf, "rb") as f:
                        contenido_pdf = f.read()

                    if not contenido_pdf:
                        logger.warning(
                            "PDF generado está vacío, se enviará sin adjunto"
                        )
                    else:
                        parametros_email["attachments"] = [
                            {
                                "filename": "Tech_Report_Semanal.pdf",
                                "content": base64.b64encode(contenido_pdf).decode(),
                            }
                        ]
                        logger.info(
                            "PDF adjuntado al email: %s bytes", len(contenido_pdf)
                        )
                except OSError as e:
                    logger.error("No se pudo leer el archivo PDF para adjuntar: %s", e)

            respuesta = resend.Emails.send(parametros_email)  # type: ignore[arg-type]  # resend no tiene stub público de SendParams
            logger.info(
                "Reporte enviado exitosamente a %s. ID de Resend: %s",
                destinatario,
                respuesta.get("id"),
            )

        except Exception as e:
            logger.error(
                "Fallo crítico al enviar el reporte por Resend a %s: %s",
                destinatario,
                e,
            )
            raise

    def _enviar_alerta_sin_datos(self, destinatario: str, nombre_usuario: str) -> None:
        """
        Envía un correo de texto simple avisando que el ETL corrió pero no encontró datos
        que coincidan con las preferencias del usuario.
        """
        try:
            parametros_email: dict[str, object] = {
                "from": settings.EMAIL_SENDER,
                "to": [destinatario],
                "subject": f"Tech Job Report: Sin novedades para {nombre_usuario}",
                "text": f"Hola {nombre_usuario}.\n\nEl motor de automatización se ejecutó correctamente, pero esta semana no se encontraron nuevas ofertas laborales que coincidan con tus preferencias de búsqueda.\n\nLa próxima semana habrá más suerte.",
            }
            resend.Emails.send(parametros_email)  # type: ignore[arg-type]  # resend no tiene stub público de SendParams
            logger.info(
                "Alerta de 'sin datos' enviada exitosamente a %s.", destinatario
            )
        except Exception as e:
            logger.error(
                "Fallo al enviar la alerta por Resend a %s: %s", destinatario, e
            )
            raise
