"""Esquema "correcto" de los CSV de gasto del MEF, usado en los escenarios con tipos.

Regla mínima, por nombre de columna:
- montos como decimal (float64);
- año y mes como entero;
- todo lo demás como texto, para conservar códigos con ceros a la izquierda y
  códigos alfanuméricos como TIPO_RECURSO.
"""

import csv

ENTEROS = {"ANO_EJE", "MES_EJE"}
MONTOS_EXTRA = {"MARCO_PRESUPUESTAL", "SALDO_EJECUCION"}


def tipo_de(columna: str) -> str:
    if columna.startswith("MONTO_") or columna in MONTOS_EXTRA:
        return "decimal"
    if columna in ENTEROS:
        return "entero"
    return "texto"


def esquema(ruta: str) -> dict[str, str]:
    """Columnas del archivo en orden, con su tipo: texto, entero o decimal."""
    with open(ruta, encoding="utf-8", newline="") as f:
        encabezado = next(csv.reader(f))
    return {col: tipo_de(col) for col in encabezado}
