"""What perudatos knows about the CSV files of the MEF open data portal.

Built by hand from the published files (2026-Gasto-FONDES.csv, 2022-Gasto-COVID-19.csv
and 2023-Gasto.csv), not from the MEF column dictionaries, which have wrong types.
"""

from __future__ import annotations

from perudatos.core.cache import CsvFormat
from perudatos.core.plan import Kind

SOURCE = "mef"
HOST = "fs.datosabiertos.mef.gob.pe"
RULES_VERSION = 1
CSV_FORMAT = CsvFormat(separator=",", quote_char='"', encoding="utf8")
DATE_FORMAT = "%d/%m/%Y"
DIALECT = (
    "Formato del MEF: UTF-8, separado por comas y entre comillas. "
    "Las comillas sin escapar dentro de un valor se toleran."
)

CODES = frozenset(
    {
        "SECTOR",
        "PLIEGO",
        "EJECUTORA",
        "SEC_EJEC",
        "NIVEL_GOBIERNO",
        "DEPARTAMENTO_EJECUTORA",
        "PROVINCIA_EJECUTORA",
        "DISTRITO_EJECUTORA",
        "DEPARTAMENTO_META",
        "PROVINCIA_META",
        "DISTRITO_META",
        "PROGRAMA_PPTO",
        "TIPO_ACT_PROY",
        "PRODUCTO_PROYECTO",
        "ACTIVIDAD_ACCION_OBRA",
        "FUNCION",
        "DIVISION_FUNCIONAL",
        "GRUPO_FUNCIONAL",
        "META",
        "FINALIDAD",
        "SEC_FUNC",
        "FUENTE_FINANCIAMIENTO",
        "RUBRO",
        "TIPO_RECURSO",
        "CATEGORIA_GASTO",
        "TIPO_TRANSACCION",
        "GENERICA",
        "SUBGENERICA",
        "SUBGENERICA_DET",
        "ESPECIFICA",
        "ESPECIFICA_DET",
        "DISPOSITIVO_LEGAL",
        "AMBITO_RESPONSABLE",
    }
)
TEXT = frozenset({"NORMA_REFERENCIA", "REFERENCIA", "DISPOSITIVO_LEGAL_DESCRIPCION"})
AMOUNTS = frozenset({"MARCO_PRESUPUESTAL", "SALDO_EJECUCION"})
INTEGERS = frozenset({"ANO_EJE", "MES_EJE"})


def kind_of(column: str) -> Kind | None:
    """Kind of a MEF column by its name; None if the column is unknown."""
    if column in CODES:
        return "code"
    if column in INTEGERS:
        return "integer"
    if column in AMOUNTS or column.startswith("MONTO_"):
        return "amount"
    if column.startswith("FECHA_"):
        return "date"
    if column in TEXT or column.endswith("_NOMBRE"):
        return "text"
    return None
