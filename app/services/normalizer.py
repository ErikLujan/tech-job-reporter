TECNOLOGIAS_VALIDAS = {
    "python",
    "javascript",
    "typescript",
    "java",
    "c#",
    "c++",
    "ruby",
    "php",
    "go",
    "golang",
    "rust",
    "swift",
    "kotlin",
    "sql",
    "postgresql",
    "mysql",
    "mongodb",
    "redis",
    "aws",
    "azure",
    "gcp",
    "docker",
    "kubernetes",
    "react",
    "angular",
    "vue",
    "node",
    "nodejs",
    "django",
    "flask",
    "fastapi",
    "spring",
    "html",
    "css",
    "git",
    "linux",
}

MAPEO_TECNOLOGIAS = {
    "py": "Python",
    "python 3": "Python",
    "python3": "Python",
    "js": "JavaScript",
    "javascript": "JavaScript",
    "react.js": "React",
    "reactjs": "React",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "aws": "AWS",
    "amazon web services": "AWS",
    "vue.js": "Vue",
    "vuejs": "Vue",
    "go": "Golang",
}


def normalizar_tecnologia(nombre_crudo: str) -> str | None:
    """
    Limpia y estandariza el nombre de una tecnología individual.

    Convierte el texto a minúsculas, elimina espacios extra y lo busca
    en el diccionario de mapeo. Si no existe un alias, devuelve el
    texto original capitalizado.

    **Args**:
        nombre_crudo (str): La etiqueta extraída directamente del portal.

    **Returns**:
        str | None: El nombre oficial de la tecnología o None si no es válida.
    """

    if not nombre_crudo:
        return None

    texto_limpio = nombre_crudo.strip().lower()

    # Si hay un mapeo explícito, usarlo tal cual (ya tiene la capitalización correcta)
    if texto_limpio in MAPEO_TECNOLOGIAS:
        return MAPEO_TECNOLOGIAS[texto_limpio]

    # Si no hay mapeo, verificar si el texto limpio está en la lista válida
    if texto_limpio in TECNOLOGIAS_VALIDAS:
        if texto_limpio == "aws":
            return "AWS"
        if texto_limpio == "sql":
            return "SQL"
        return texto_limpio.capitalize()

    return None


def procesar_tecnologias(tecnologias_raw: list[str]) -> list[str]:
    """
    Procesa una lista completa de tecnologías crudas.

    Aplica la normalización a cada elemento y elimina duplicados
    (por ejemplo, si un anuncio decía "Python" y "Py" al mismo tiempo).

    **Args**:
        tecnologias_raw (List[str]): Lista de etiquetas originales.

    **Returns**:
        List[str]: Lista de etiquetas estandarizadas y sin repetir.
    """

    tecnologias_limpias = set()

    for tech in tecnologias_raw:
        tech_valida = normalizar_tecnologia(tech)
        if tech_valida:
            tecnologias_limpias.add(tech_valida)

    return list(tecnologias_limpias)
