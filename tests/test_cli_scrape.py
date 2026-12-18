"""Tests de integración para el CLI (subcomando scrape)."""

from unittest.mock import patch

from app.cli import scrape_tecnologia, scrape_todas


class TestScrapeTecnologia:
    """Tests para scrape_tecnologia."""

    def test_scrape_exitoso(self, monkeypatch):
        """Tests flujo completo de scrape para una tecnología."""
        mock_html = "<html><table><tr class='job' data-url='/job/1'><h2 itemprop='title'>Python Dev</h2><h3 itemprop='name'>TechCorp</h3><td class='tags'><h3>python</h3></td></tr></table></html>"

        with (
            patch(
                "app.cli.obtener_html_renderizado", return_value=mock_html
            ) as mock_extractor,
            patch(
                "app.cli.guardar_ofertas_en_db",
                return_value={
                    "exito": True,
                    "insertados": 1,
                    "mensaje": "1 ofertas insertadas correctamente.",
                },
            ) as mock_repo,
        ):
            resultado = scrape_tecnologia("python")

        assert resultado["exito"] is True
        assert resultado["insertados"] == 1
        mock_extractor.assert_called_once_with(
            "https://remoteok.com/remote-python-jobs"
        )
        mock_repo.assert_called_once()

    def test_scrape_sin_ofertas(self, monkeypatch):
        """Tests cuando no hay ofertas para la tecnología."""
        mock_html = "<html><table></table></html>"

        with (
            patch("app.cli.obtener_html_renderizado", return_value=mock_html),
            patch("app.cli.guardar_ofertas_en_db") as mock_repo,
        ):
            resultado = scrape_tecnologia("python")

        assert resultado["exito"] is True
        assert resultado["insertados"] == 0
        mock_repo.assert_not_called()

    def test_scrape_error_extractor(self, monkeypatch):
        """Tests error en el extractor se propaga como fallo."""
        with (
            patch("app.cli.obtener_html_renderizado", side_effect=Exception("Timeout")),
            patch("app.cli.guardar_ofertas_en_db") as mock_repo,
        ):
            resultado = scrape_tecnologia("python")

        assert resultado["exito"] is False
        assert resultado["insertados"] == 0
        assert "Error" in resultado["mensaje"]
        mock_repo.assert_not_called()


class TestScrapeTodas:
    """Tests para scrape_todas."""

    def test_scrape_todas_exitoso(self, monkeypatch):
        """Tests scrape_todas itera sobre todas las tecnologías."""
        mock_html = "<html><table><tr class='job' data-url='/job/1'><h2 itemprop='title'>Dev</h2><h3 itemprop='name'>Corp</h3><td class='tags'><h3>python</h3></td></tr></table></html>"

        with (
            patch("app.cli.obtener_html_renderizado", return_value=mock_html),
            patch(
                "app.cli.guardar_ofertas_en_db",
                return_value={"exito": True, "insertados": 1, "mensaje": "OK"},
            ),
        ):
            resultado = scrape_todas()

        assert resultado["exito"] is True
        assert (
            resultado["tecnologias_procesadas"] == 7
        )  # python, javascript, java, go, rust, data, devops
        assert resultado["total_insertados"] == 7  # 1 por tecnología

    def test_scrape_todas_parcial_fallo(self, monkeypatch):
        """Tests que un fallo en una tecnología no detiene las demás."""
        mock_html = "<html><table><tr class='job' data-url='/job/1'><h2 itemprop='title'>Dev</h2><h3 itemprop='name'>Corp</h3><td class='tags'><h3>python</h3></td></tr></table></html>"

        call_count = {"n": 0}

        def mock_guardar(*args, **kwargs):
            call_count["n"] += 1
            if call_count["n"] == 2:  # Segunda tecnología falla
                return {"exito": False, "insertados": 0, "mensaje": "Error BD"}
            return {"exito": True, "insertados": 1, "mensaje": "OK"}

        with (
            patch("app.cli.obtener_html_renderizado", return_value=mock_html),
            patch("app.cli.guardar_ofertas_en_db", side_effect=mock_guardar),
        ):
            resultado = scrape_todas()

        assert resultado["tecnologias_procesadas"] == 7
        assert resultado["tecnologias_exitosas"] == 6  # Una falló
        assert resultado["total_insertados"] == 6
