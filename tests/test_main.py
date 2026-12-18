"""Tests de integración para app.main module."""

import os
from unittest.mock import MagicMock, patch

import pytest

from app.main import main


class TestMainPipeline:
    """Tests para la orquestación del pipeline principal."""

    @patch("app.main.DatabaseClient")
    @patch("app.main.DataAnalyzer")
    @patch("app.main.PDFGenerator")
    @patch("app.main.EmailSender")
    @patch("app.main.AIClient")
    def test_pipeline_calls_services_in_order(
        self,
        mock_ai_client_class,
        mock_email_sender_class,
        mock_pdf_generator_class,
        mock_analyzer_class,
        mock_db_client_class,
        sample_suscriptores,
        sample_analisis,
    ):
        """Test que el pipeline llama a cada servicio en el orden correcto."""
        import uuid

        # Ofertas con IDs UUID válidos y enlaces que coinciden con sample_analisis dream_jobs
        ofertas_con_uuid = [
            {
                "id": str(uuid.uuid4()),
                "titulo": "Senior Backend Developer Python",
                "empresa": "TechCorp SA",
                "enlace": "https://jobs.techcorp.com/1",
                "salario": "$100k",
                "tecnologias_normalizadas": ["python"],
                "creado_en": "2026-12-17T10:00:00Z",
            },
            {
                "id": str(uuid.uuid4()),
                "titulo": "Python Developer - Django",
                "empresa": "DataFlow Inc",
                "enlace": "https://jobs.dataflow.com/3",
                "salario": "$90k",
                "tecnologias_normalizadas": ["python", "django"],
                "creado_en": "2026-12-17T11:00:00Z",
            },
        ]

        # Setup mocks
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.return_value = ofertas_con_uuid
        mock_db.obtener_suscriptores.return_value = sample_suscriptores[
            :2
        ]  # solo activos
        mock_db_client_class.return_value = mock_db

        mock_analyzer = MagicMock()
        mock_analyzer.generar_estadisticas.return_value = sample_analisis
        mock_analyzer_class.return_value = mock_analyzer

        mock_ai = MagicMock()
        mock_ai.generar_resumen.return_value = "AI summary text"
        mock_ai_client_class.return_value = mock_ai

        mock_pdf = MagicMock()
        mock_pdf.generar_reporte.return_value = "/tmp/test_report.pdf"
        mock_pdf_generator_class.return_value = mock_pdf

        mock_email = MagicMock()
        mock_email_sender_class.return_value = mock_email

        # Mock file cleanup
        with (
            patch("os.path.exists", return_value=True),
            patch("os.remove") as mock_remove,
        ):
            main()

        # Verificar orden de llamadas
        mock_db.obtener_ofertas_no_reportadas.assert_called_once_with(dias=1)
        mock_db.obtener_suscriptores.assert_called_once()
        # analyzer se llama una vez por suscriptor (2 activos)
        assert mock_analyzer.generar_estadisticas.call_count == 2
        # AI client se llama una vez por suscriptor
        assert mock_ai.generar_resumen.call_count == 2
        # PDF se genera una vez por suscriptor
        assert mock_pdf.generar_reporte.call_count == 2
        mock_email.enviar_reporte.assert_called()

        # Verificar limpieza de PDF se intentó
        assert mock_remove.called

        # Verificar estadísticas diarias se guardó una sola vez
        mock_db.guardar_estadisticas_diarias.assert_called_once()

        # Verificar ofertas marcadas como reportadas
        mock_db.marcar_ofertas_reportadas.assert_called_once()

    @patch("app.main.DatabaseClient")
    def test_no_ofertas_aborts_early(self, mock_db_client_class, caplog):
        """Test pipeline aborta si no hay ofertas no reportadas."""
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.return_value = []
        mock_db_client_class.return_value = mock_db

        main()

        assert "No hay ofertas nuevas no reportadas" in caplog.text

        # No debe guardar estadísticas ni marcar ofertas
        mock_db.guardar_estadisticas_diarias.assert_not_called()
        mock_db.marcar_ofertas_reportadas.assert_not_called()

    @patch("app.main.DatabaseClient")
    def test_no_suscriptores_aborts_early(
        self, mock_db_client_class, sample_ofertas, caplog
    ):
        """Test pipeline aborta si no hay suscriptores activos."""
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.return_value = sample_ofertas
        mock_db.obtener_suscriptores.return_value = []
        mock_db_client_class.return_value = mock_db

        main()

        assert "No hay suscriptores activos" in caplog.text

        # No debe guardar estadísticas
        mock_db.guardar_estadisticas_diarias.assert_not_called()

    @patch("app.main.DatabaseClient")
    @patch("app.main.DataAnalyzer")
    @patch("app.main.PDFGenerator")
    @patch("app.main.EmailSender")
    @patch("app.main.AIClient")
    def test_user_failure_continues_to_next(
        self,
        mock_ai_client_class,
        mock_email_sender_class,
        mock_pdf_generator_class,
        mock_analyzer_class,
        mock_db_client_class,
        sample_ofertas,
        sample_suscriptores,
        sample_analisis,
    ):
        """Test que fallo de un usuario continua al siguiente."""
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.return_value = sample_ofertas
        mock_db.obtener_suscriptores.return_value = sample_suscriptores[:2]
        mock_db_client_class.return_value = mock_db

        mock_analyzer = MagicMock()
        mock_analyzer.generar_estadisticas.return_value = sample_analisis
        mock_analyzer_class.return_value = mock_analyzer

        mock_ai = MagicMock()
        mock_ai.generar_resumen.return_value = "AI summary"
        mock_ai_client_class.return_value = mock_ai

        mock_pdf = MagicMock()
        mock_pdf.generar_reporte.return_value = "/tmp/test.pdf"
        mock_pdf_generator_class.return_value = mock_pdf

        # Primer usuario falla, segundo succeeds
        mock_email = MagicMock()
        mock_email.enviar_reporte.side_effect = [
            Exception("Send failed"),
            None,
        ]
        mock_email_sender_class.return_value = mock_email

        with patch("os.path.exists", return_value=True), patch("os.remove"):
            main()

        # Debe haber intentado enviar para ambos usuarios
        assert mock_email.enviar_reporte.call_count == 2

    @patch("app.main.DatabaseClient")
    @patch("app.main.DataAnalyzer")
    @patch("app.main.PDFGenerator")
    @patch("app.main.EmailSender")
    @patch("app.main.AIClient")
    def test_pdf_cleanup_in_finally_block(
        self,
        mock_ai_client_class,
        mock_email_sender_class,
        mock_pdf_generator_class,
        mock_analyzer_class,
        mock_db_client_class,
        sample_ofertas,
        sample_suscriptores,
        sample_analisis,
    ):
        """Test archivo temp PDF se limpia en bloque finally."""
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.return_value = sample_ofertas[:1]
        mock_db.obtener_suscriptores.return_value = sample_suscriptores[:1]
        mock_db_client_class.return_value = mock_db

        mock_analyzer = MagicMock()
        mock_analyzer.generar_estadisticas.return_value = sample_analisis
        mock_analyzer_class.return_value = mock_analyzer

        mock_ai = MagicMock()
        mock_ai.generar_resumen.return_value = "AI summary"
        mock_ai_client_class.return_value = mock_ai

        mock_pdf = MagicMock()
        mock_pdf.generar_reporte.return_value = "/tmp/test_report.pdf"
        mock_pdf_generator_class.return_value = mock_pdf

        mock_email = MagicMock()
        mock_email_sender_class.return_value = mock_email

        with (
            patch("os.path.exists", return_value=True),
            patch("os.remove") as mock_remove,
        ):
            main()

            # Verificar limpieza se llamó para la ruta del PDF
            mock_remove.assert_called_with("/tmp/test_report.pdf")

    @patch("app.main.DatabaseClient")
    def test_critical_failure_exits_with_code_1(
        self, mock_db_client_class, sample_ofertas
    ):
        """Test error crítico de BD sale con código 1."""
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.side_effect = Exception(
            "DB connection failed"
        )
        mock_db_client_class.return_value = mock_db

        with pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 1

    @patch("app.main.DatabaseClient")
    @patch("app.main.DataAnalyzer")
    @patch("app.main.PDFGenerator")
    @patch("app.main.EmailSender")
    @patch("app.main.AIClient")
    def test_pdf_exists_at_send_time_and_is_removed_after_iteration(
        self,
        mock_ai_client_class,
        mock_email_sender_class,
        mock_pdf_generator_class,
        mock_analyzer_class,
        mock_db_client_class,
        sample_ofertas,
        sample_suscriptores,
        sample_analisis,
        tmp_path,
    ):
        """Test la ruta del PDF existe al enviar y se borra al cerrar la iteración."""
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.return_value = sample_ofertas[:1]
        mock_db.obtener_suscriptores.return_value = sample_suscriptores[:1]
        mock_db_client_class.return_value = mock_db

        mock_analyzer = MagicMock()
        mock_analyzer.generar_estadisticas.return_value = sample_analisis
        mock_analyzer_class.return_value = mock_analyzer

        mock_ai = MagicMock()
        mock_ai.generar_resumen.return_value = "AI summary"
        mock_ai_client_class.return_value = mock_ai

        ruta_pdf = tmp_path / "reporte.pdf"

        def fake_generar_reporte(_datos):
            ruta_pdf.write_bytes(b"%PDF-1.4 test")
            return str(ruta_pdf)

        mock_pdf = MagicMock()
        mock_pdf.generar_reporte.side_effect = fake_generar_reporte
        mock_pdf_generator_class.return_value = mock_pdf

        visto: dict[str, object] = {}

        def fake_enviar_reporte(
            *,
            datos_analisis,
            destinatario,
            nombre_usuario,
            ruta_pdf=None,
            preferencias_busqueda=None,
        ):
            visto["ruta_pdf"] = ruta_pdf
            visto["existe_al_enviar"] = bool(ruta_pdf and os.path.exists(ruta_pdf))
            visto["preferencias_busqueda"] = preferencias_busqueda

        mock_email = MagicMock()
        mock_email.enviar_reporte.side_effect = fake_enviar_reporte
        mock_email_sender_class.return_value = mock_email

        main()

        assert visto["ruta_pdf"] == str(ruta_pdf)
        assert visto["existe_al_enviar"] is True
        assert visto["preferencias_busqueda"] == "python"
        assert not ruta_pdf.exists()

    @patch("app.main.DatabaseClient")
    @patch("app.main.DataAnalyzer")
    @patch("app.main.PDFGenerator")
    @patch("app.main.EmailSender")
    @patch("app.main.AIClient")
    def test_remove_failure_does_not_stop_next_subscriber(
        self,
        mock_ai_client_class,
        mock_email_sender_class,
        mock_pdf_generator_class,
        mock_analyzer_class,
        mock_db_client_class,
        sample_ofertas,
        sample_suscriptores,
        sample_analisis,
        tmp_path,
    ):
        """Test fallo de os.remove en un suscriptor no frena al siguiente."""
        mock_db = MagicMock()
        mock_db.obtener_ofertas_no_reportadas.return_value = sample_ofertas[:2]
        mock_db.obtener_suscriptores.return_value = sample_suscriptores[:2]
        mock_db_client_class.return_value = mock_db

        mock_analyzer = MagicMock()
        mock_analyzer.generar_estadisticas.return_value = sample_analisis
        mock_analyzer_class.return_value = mock_analyzer

        mock_ai = MagicMock()
        mock_ai.generar_resumen.return_value = "AI summary"
        mock_ai_client_class.return_value = mock_ai

        contador = {"n": 0}

        def fake_generar_reporte(_datos):
            contador["n"] += 1
            ruta = tmp_path / f"reporte_{contador['n']}.pdf"
            ruta.write_bytes(b"%PDF-1.4 test")
            return str(ruta)

        mock_pdf = MagicMock()
        mock_pdf.generar_reporte.side_effect = fake_generar_reporte
        mock_pdf_generator_class.return_value = mock_pdf

        mock_email = MagicMock()
        mock_email_sender_class.return_value = mock_email

        remove_real = os.remove
        llamadas_remove = {"n": 0}

        def remove_fallido(path: str) -> None:
            llamadas_remove["n"] += 1
            if llamadas_remove["n"] == 1:
                raise OSError("permiso denegado")
            remove_real(path)

        with patch("app.main.os.remove", side_effect=remove_fallido):
            main()

        assert mock_email.enviar_reporte.call_count == 2
        assert mock_analyzer.generar_estadisticas.call_count == 2
