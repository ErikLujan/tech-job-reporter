"""Contrato de esquema: la SQL de bootstrap debe declarar lo que el código usa.

Derivado de app/services/db_client.py (tablas, filtros, payload),
app/services/analyzer.py (columnas consumidas) y app/services/email_sender.py
(campos renderizados).
"""

import re
from pathlib import Path

import pytest

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "supabase" / "schema.sql"

TABLES: dict[str, list[str]] = {
    "suscriptores": [
        "id",
        "email",
        "nombre",
        "preferencias_busqueda",
        "activo",
        "creado_en",
    ],
    "ofertas_laborales": [
        "id",
        "titulo",
        "empresa",
        "enlace",
        "salario",
        "tecnologias_normalizadas",
        "creado_en",
    ],
    "estadisticas_diarias": [
        "id",
        "total_ofertas",
        "top_tecnologias",
        "creado_en",
    ],
    "ofertas_reportadas": [
        "id",
        "oferta_id",
        "reportada_en",
    ],
}


def _schema() -> str:
    assert SCHEMA_PATH.exists(), f"Falta el archivo de esquema: {SCHEMA_PATH}"
    return SCHEMA_PATH.read_text(encoding="utf-8")


def _create_table_block(schema: str, table: str) -> str:
    pattern = re.compile(
        rf"create\s+table\s+if\s+not\s+exists\s+(?:public\.)?{table}\s*\((.*?)\)\s*;",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(schema)
    assert match, f"No se encontró 'create table if not exists {table}' en schema.sql"
    return match.group(1)


def _columns_in_block(block: str) -> set[str]:
    columns: set[str] = set()
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("--"):
            continue
        first_token = line.split(maxsplit=1)[0].strip('"')
        if first_token.lower() in {
            "constraint",
            "primary",
            "foreign",
            "unique",
            "check",
        }:
            continue
        columns.add(first_token.lower())
    return columns


@pytest.mark.parametrize("table", sorted(TABLES))
def test_table_declares_every_column_the_code_uses(table: str) -> None:
    schema = _schema()
    block = _create_table_block(schema, table)
    declared = _columns_in_block(block)

    missing = [column for column in TABLES[table] if column not in declared]
    assert not missing, (
        f"La tabla {table} en schema.sql no declara: {', '.join(missing)}"
    )


@pytest.mark.parametrize("table", sorted(TABLES))
def test_table_enables_row_level_security(table: str) -> None:
    schema = _schema()
    pattern = re.compile(
        rf"alter\s+table\s+(?:public\.)?{table}\s+enable\s+row\s+level\s+security\s*;",
        re.IGNORECASE,
    )
    assert pattern.search(schema), f"schema.sql no habilita RLS en {table}"
