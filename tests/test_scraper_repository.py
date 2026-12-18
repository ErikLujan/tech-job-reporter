"""Tests para app.services.repository module."""

from unittest.mock import MagicMock, patch

from app.models.job import OfertaLaboral
from app.services.repository import guardar_ofertas_en_db


class TestGuardarOfertasEnDB:
    """Tests para la función guardar_ofertas_en_db."""

    def test_lista_vacia_retorna_exito_cero(self):
        """Tests que lista vacía retorna éxito con 0 insertados."""
        resultado = guardar_ofertas_en_db([])
        assert resultado == {
            "exito": True,
            "insertados": 0,
            "mensaje": "No se recibieron ofertas para guardar.",
        }

    def test_upsert_exitoso(self, monkeypatch):
        """Tests upsert exitoso con datos válidos."""
        ofertas = [
            OfertaLaboral(
                titulo="Python Developer",
                empresa="TechCorp",
                enlace="https://remoteok.com/job/1",
                tecnologias_raw=["python"],
                tecnologias_normalizadas=["Python"],
                salario="$100k",
            )
        ]

        mock_response = MagicMock()
        mock_response.data = [{"id": "1"}]

        mock_table = MagicMock()
        mock_upsert = MagicMock()
        mock_upsert.execute.return_value = mock_response
        mock_table.upsert.return_value = mock_upsert

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        with patch("app.services.repository.DatabaseClient") as mock_db_class:
            mock_db = MagicMock()
            mock_db.cliente = mock_client
            mock_db_class.return_value = mock_db

            resultado = guardar_ofertas_en_db(ofertas)

        assert resultado["exito"] is True
        assert resultado["insertados"] == 1
        assert "insertadas correctamente" in resultado["mensaje"]

    def test_upsert_sin_nuevos_registros(self, monkeypatch):
        """Tests cuando no hay nuevos registros (duplicados)."""
        ofertas = [
            OfertaLaboral(
                titulo="Python Developer",
                empresa="TechCorp",
                enlace="https://remoteok.com/job/1",
                tecnologias_raw=["python"],
                tecnologias_normalizadas=["Python"],
                salario="$100k",
            )
        ]

        mock_response = MagicMock()
        mock_response.data = []  # Sin datos = duplicados

        mock_table = MagicMock()
        mock_upsert = MagicMock()
        mock_upsert.execute.return_value = mock_response
        mock_table.upsert.return_value = mock_upsert

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        with patch("app.services.repository.DatabaseClient") as mock_db_class:
            mock_db = MagicMock()
            mock_db.cliente = mock_client
            mock_db_class.return_value = mock_db

            resultado = guardar_ofertas_en_db(ofertas)

        assert resultado["exito"] is True
        assert resultado["insertados"] == 0
        assert "ya existían" in resultado["mensaje"]

    def test_error_de_base_de_datos_retorna_fallo(self, monkeypatch):
        """Tests que errores de BD se capturan y retornan fallo."""
        ofertas = [
            OfertaLaboral(
                titulo="Python Developer",
                empresa="TechCorp",
                enlace="https://remoteok.com/job/1",
                tecnologias_raw=["python"],
                tecnologias_normalizadas=["Python"],
                salario="$100k",
            )
        ]

        mock_table = MagicMock()
        mock_upsert = MagicMock()
        mock_upsert.execute.side_effect = Exception("Connection failed")
        mock_table.upsert.return_value = mock_upsert

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        with patch("app.services.repository.DatabaseClient") as mock_db_class:
            mock_db = MagicMock()
            mock_db.cliente = mock_client
            mock_db_class.return_value = mock_db

            resultado = guardar_ofertas_en_db(ofertas)

        assert resultado["exito"] is False
        assert resultado["insertados"] == 0
        assert "Error al insertar ofertas" in resultado["mensaje"]
