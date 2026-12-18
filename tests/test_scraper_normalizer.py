"""Tests para app.services.normalizer module."""

from app.services.normalizer import normalizar_tecnologia, procesar_tecnologias


class TestNormalizarTecnologia:
    """Tests para la función normalizar_tecnologia."""

    def test_alias_conocidos_se_mapean_correctamente(self):
        """Tests que los alias conocidos se mapean al nombre canónico."""
        assert normalizar_tecnologia("py") == "Python"
        assert normalizar_tecnologia("python3") == "Python"
        assert normalizar_tecnologia("js") == "JavaScript"
        assert normalizar_tecnologia("reactjs") == "React"
        assert normalizar_tecnologia("nodejs") == "Node.js"
        assert normalizar_tecnologia("postgres") == "PostgreSQL"
        assert normalizar_tecnologia("aws") == "AWS"
        assert normalizar_tecnologia("go") == "Golang"

    def test_mayusculas_y_espacios_se_normalizan(self):
        """Tests que mayúsculas y espacios extra no afectan el resultado."""
        assert normalizar_tecnologia("  PYTHON  ") == "Python"
        assert normalizar_tecnologia("JavaScript") == "JavaScript"
        assert normalizar_tecnologia("  NODE.JS  ") == "Node.js"

    def test_tecnologia_no_valida_retorna_none(self):
        """Tests que tecnologías no en la lista válida retornan None."""
        assert normalizar_tecnologia("cobol") is None
        assert normalizar_tecnologia("foobar") is None
        assert normalizar_tecnologia("") is None

    def test_none_input_retorna_none(self):
        """Tests que None como entrada retorna None."""
        assert normalizar_tecnologia(None) is None


class TestProcesarTecnologias:
    """Tests para la función procesar_tecnologias."""

    def test_lista_vacia_retorna_lista_vacia(self):
        """Tests que una lista vacía retorna lista vacía."""
        assert procesar_tecnologias([]) == []

    def test_elimina_duplicados(self):
        """Tests que duplicados (ej. Python + Py) se eliminan."""
        resultado = procesar_tecnologias(["Python", "Py", "python3"])
        assert resultado == ["Python"]

    def test_filtra_tecnologias_invalidas(self):
        """Tests que tecnologías no válidas se filtran."""
        resultado = procesar_tecnologias(["Python", "foobar", "JavaScript"])
        assert set(resultado) == {"Python", "JavaScript"}

    def test_normaliza_cada_elemento(self):
        """Tests que cada elemento se normaliza individualmente."""
        resultado = procesar_tecnologias(["py", "js", "reactjs"])
        assert set(resultado) == {"Python", "JavaScript", "React"}

    def test_maneja_none_en_lista(self):
        """Tests que None en la lista se ignora sin error."""
        resultado = procesar_tecnologias(["Python", None, "JavaScript"])
        assert set(resultado) == {"Python", "JavaScript"}
