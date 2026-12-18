"""Tests para app.services.db_client module."""

from unittest.mock import MagicMock, patch

import pytest
from postgrest import APIError

from app.services.db_client import DatabaseClient


class TestObtenerOfertasRecientes:
    """Tests para el método obtener_ofertas_recientes."""

    def test_method_signature(self):
        """Test que el método existe y es invocable."""
        assert callable(DatabaseClient.obtener_ofertas_recientes)

    def test_method_signature_has_dias_param(self):
        """Test que el método tiene parámetro dias con default."""
        import inspect

        sig = inspect.signature(DatabaseClient.obtener_ofertas_recientes)
        assert "dias" in sig.parameters
        assert sig.parameters["dias"].default == 7


class TestObtenerOfertasNoReportadas:
    """Tests para el método obtener_ofertas_no_reportadas."""

    def test_method_signature(self):
        """Test que el método existe y es invocable."""
        assert callable(DatabaseClient.obtener_ofertas_no_reportadas)

    def test_method_signature_has_dias_param(self):
        """Test que el método tiene parámetro dias con default 1."""
        import inspect

        sig = inspect.signature(DatabaseClient.obtener_ofertas_no_reportadas)
        assert "dias" in sig.parameters
        assert sig.parameters["dias"].default == 1

    def _mock_client_for_no_reportadas(
        self, mock_client, data_reportadas, data_ofertas, error=None
    ):
        """Configura mock_client para devolver datos de ofertas_reportadas y ofertas_laborales."""
        mock_exec_reportadas = MagicMock()
        mock_exec_reportadas.data = data_reportadas

        mock_exec_ofertas = MagicMock()
        mock_exec_ofertas.data = data_ofertas

        mock_table = MagicMock()
        mock_select = MagicMock()
        mock_table.select.return_value = mock_select

        # Primera consulta: table("ofertas_reportadas").select("oferta_id").execute()
        mock_select.execute.return_value = mock_exec_reportadas

        # Segunda consulta: table("ofertas_laborales").select("*").gte().order().not_.in_().execute()
        mock_gte = MagicMock()
        mock_select.gte.return_value = mock_gte
        mock_order = MagicMock()
        mock_gte.order.return_value = mock_order

        if error:
            mock_order.execute.side_effect = error
        else:
            mock_not_in = MagicMock()
            mock_order.not_.in_.return_value = mock_not_in
            mock_not_in.execute.return_value = mock_exec_ofertas
            # También configurar execute() directamente en el orden (camino sin not_.in_())
            mock_order.execute.return_value = mock_exec_ofertas

        mock_client.table.return_value = mock_table
        return mock_client

    def test_excluye_ofertas_ya_reportadas(self, monkeypatch):
        """Test que ofertas en ofertas_reportadas no se incluyen en el resultado."""
        mock_client = MagicMock()
        # data_ofertas ya viene filtrada por PostgREST (sin las reportadas)
        self._mock_client_for_no_reportadas(
            mock_client,
            data_reportadas=[{"oferta_id": "a47f21e2-8140-4f46-984d-4ba35546e686"}],
            data_ofertas=[
                {"id": "b58f21e2-8140-4f46-984d-4ba35546e687", "titulo": "Nueva"},
            ],
        )

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            result = client.obtener_ofertas_no_reportadas(dias=1)

        assert len(result) == 1
        assert result[0]["titulo"] == "Nueva"
        # Verificar que se llamó a not_.in_ con el ID reportado
        mock_client.table.return_value.select.return_value.gte.return_value.order.return_value.not_.in_.assert_called_once_with(
            "id", ["a47f21e2-8140-4f46-984d-4ba35546e686"]
        )

    def test_retorna_ofertas_sin_excluir_cuando_no_hay_reportadas(self, monkeypatch):
        """Test que si no hay ofertas reportadas, no se aplica not_.in_ y devuelve todas."""
        mock_client = MagicMock()
        self._mock_client_for_no_reportadas(
            mock_client,
            data_reportadas=[],
            data_ofertas=[
                {"id": "b58f21e2-8140-4f46-984d-4ba35546e687", "titulo": "Nueva"},
            ],
        )

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            result = client.obtener_ofertas_no_reportadas(dias=1)

        assert len(result) == 1
        assert result[0]["titulo"] == "Nueva"
        # Verificar que NO se llamó a not_.in_ cuando no hay IDs para excluir
        mock_client.table.return_value.select.return_value.gte.return_value.order.return_value.not_.assert_not_called()

    def test_error_propagates(self):
        """Test que error de base de datos se propaga."""
        error = APIError({"message": "Connection failed", "code": "500"})
        error.code = "500"
        error.status_code = 500

        mock_client = MagicMock()
        self._mock_client_for_no_reportadas(
            mock_client,
            data_reportadas=[],
            data_ofertas=[],
            error=error,
        )

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            with pytest.raises(APIError):
                client.obtener_ofertas_no_reportadas(dias=1)


class TestMarcarOfertasReportadas:
    """Tests para el método marcar_ofertas_reportadas."""

    def test_lista_vacia_no_hace_nada(self, monkeypatch):
        """Test que lista vacía no llama a la base de datos."""
        mock_client = MagicMock()

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            client.marcar_ofertas_reportadas([])

        mock_client.table.assert_not_called()

    def test_upsert_con_on_conflict_oferta_id(self, monkeypatch):
        """Test que usa upsert con on_conflict en oferta_id."""
        import uuid

        mock_client = MagicMock()
        mock_execute = MagicMock()
        mock_client.table.return_value.upsert.return_value.execute.return_value = (
            mock_execute
        )

        ids = [uuid.uuid4(), uuid.uuid4()]

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            client.marcar_ofertas_reportadas(ids)

        mock_client.table.assert_called_with("ofertas_reportadas")
        upsert_call = mock_client.table.return_value.upsert.call_args
        assert upsert_call.kwargs.get("on_conflict") == "oferta_id"
        assert upsert_call.kwargs.get("ignore_duplicates") is True
        mock_client.table.return_value.upsert.return_value.execute.assert_called_once()

    def test_error_propagates(self):
        """Test que error de base de datos se propaga."""
        import uuid

        error = APIError({"message": "Insert failed", "code": "500"})
        error.code = "500"
        error.status_code = 500

        mock_client = MagicMock()
        mock_client.table.return_value.upsert.return_value.execute.side_effect = error

        ids = [uuid.uuid4()]

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            with pytest.raises(APIError):
                client.marcar_ofertas_reportadas(ids)


class TestGuardarEstadisticasDiarias:
    """Tests para el método guardar_estadisticas_diarias."""

    def test_happy_path_calls_insert(self, sample_analisis):
        """Test inserción exitosa llama a Supabase en tabla estadisticas_diarias."""
        mock_client = MagicMock()
        mock_execute = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.return_value = (
            mock_execute
        )

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            client.guardar_estadisticas_diarias(sample_analisis)

        mock_client.table.assert_called_with("estadisticas_diarias")
        mock_client.table.return_value.insert.assert_called_once()
        mock_client.table.return_value.insert.return_value.execute.assert_called_once()

    def test_hay_datos_false_skips_insert(self):
        """Test que hay_datos=False saltea la inserción en base de datos."""
        analisis = {"hay_datos": False, "total_ofertas": 0, "top_tecnologias": []}
        mock_client = MagicMock()

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            client.guardar_estadisticas_diarias(analisis)

        mock_client.table.assert_not_called()

    def test_invalid_top_tecnologias_raises_type_error(self):
        """Test estructura inválida de top_tecnologias lanza TypeError."""
        analisis = {
            "hay_datos": True,
            "total_ofertas": 5,
            "top_tecnologias": "not a list",  # inválido
        }
        mock_client = MagicMock()

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            with pytest.raises(TypeError) as exc_info:
                client.guardar_estadisticas_diarias(analisis)
        assert "top_tecnologias debe ser una lista" in str(exc_info.value)

    def test_missing_nombre_raises_value_error(self):
        """Test 'nombre' faltante en top_tecnologias lanza ValueError."""
        analisis = {
            "hay_datos": True,
            "total_ofertas": 5,
            "top_tecnologias": [{"cantidad": 10}],  # falta nombre
        }
        mock_client = MagicMock()

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            with pytest.raises(ValueError) as exc_info:
                client.guardar_estadisticas_diarias(analisis)
        assert "faltan claves requeridas" in str(exc_info.value)

    def test_non_int_cantidad_raises_type_error(self):
        """Test cantidad no entera lanza TypeError."""
        analisis = {
            "hay_datos": True,
            "total_ofertas": 5,
            "top_tecnologias": [
                {"nombre": "python", "cantidad": "diez"}
            ],  # string no int
        }
        mock_client = MagicMock()

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            with pytest.raises(TypeError) as exc_info:
                client.guardar_estadisticas_diarias(analisis)
        assert "cantidad debe ser int" in str(exc_info.value)

    def test_insert_error_propagates(self, sample_analisis):
        """Test que error de inserción se propaga."""
        error = APIError({"message": "Insert failed", "code": "500"})
        error.code = "500"
        error.status_code = 500

        mock_client = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.side_effect = error

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            with pytest.raises(APIError):
                client.guardar_estadisticas_diarias(sample_analisis)

    def test_guardar_estadisticas_alias_deprecado(self, sample_analisis, caplog):
        """Test que el alias deprecado guardar_estadisticas llama al nuevo método."""
        mock_client = MagicMock()
        mock_execute = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.return_value = (
            mock_execute
        )

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            client.guardar_estadisticas(sample_analisis)

        mock_client.table.assert_called_with("estadisticas_diarias")
        assert "deprecado" in caplog.text


class TestObtenerSuscriptores:
    """Tests para el método obtener_suscriptores."""

    def test_happy_path_returns_active_subscribers(self, sample_suscriptores):
        """Test consulta exitosa devuelve solo suscriptores activos."""
        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value.data = [
            s for s in sample_suscriptores if s["activo"]
        ]

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            result = client.obtener_suscriptores()

        assert len(result) == 2
        assert all(s["activo"] for s in result)

    def test_empty_returns_empty_list(self):
        """Test tabla de suscriptores vacía devuelve lista vacía."""
        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value.data = []

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            result = client.obtener_suscriptores()

        assert result == []

    def test_error_propagates(self):
        """Test que error de base de datos se propaga."""
        error = APIError({"message": "Connection failed", "code": "500"})
        error.code = "500"
        error.status_code = 500

        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = error

        with patch("app.services.db_client.create_client", return_value=mock_client):
            client = DatabaseClient()
            with pytest.raises(APIError):
                client.obtener_suscriptores()
