"""Una función por motor y escenario. Cada una devuelve métricas de corrección.

Escenarios:
  A  lectura sin ajustes (configuración por defecto del motor)
  B  lectura con el esquema correcto (esquema.py)
  C  conversión de CSV a Parquet con el esquema correcto
  D  consulta sobre Parquet: devengado total por departamento
"""

import os
import shutil

from esquema import esquema

COL_CODIGO = "PLIEGO"
COL_ALFANUM = "TIPO_RECURSO"
CONSULTA_GRUPO = "DEPARTAMENTO_EJECUTORA_NOMBRE"
CONSULTA_SUMA = "MONTO_DEVENGADO"


# --- pandas -----------------------------------------------------------------------


def _pandas_metricas(df):
    m = {"filas": len(df), "columnas": len(df.columns)}
    if COL_CODIGO in df:
        col = df[COL_CODIGO]
        m["codigo_tipo"] = str(col.dtype)
        m["codigo_con_ceros"] = int(col.astype(str).str.startswith("0").sum())
    if COL_ALFANUM in df:
        m["alfanum_tipo"] = str(df[COL_ALFANUM].dtype)
        m["alfanum_nulos"] = int(df[COL_ALFANUM].isna().sum())
    return m


def _pandas_dtypes(ruta):
    import pandas as pd

    mapa = {"texto": pd.StringDtype(), "entero": "Int64", "decimal": "float64"}
    return {c: mapa[t] for c, t in esquema(ruta).items()}


def pandas(escenario, ruta, salida, motor_pyarrow=False):
    import pandas as pd

    kw = {"engine": "pyarrow"} if motor_pyarrow else {}
    if escenario == "A":
        return _pandas_metricas(pd.read_csv(ruta, **kw))
    if escenario in ("B", "C"):
        df = pd.read_csv(ruta, dtype=_pandas_dtypes(ruta), **kw)
        if escenario == "B":
            return _pandas_metricas(df)
        df.to_parquet(salida, index=False)
        return {"filas": len(df), "parquet_bytes": _tamano(salida)}
    if escenario == "D":
        df = pd.read_parquet(ruta, columns=[CONSULTA_GRUPO, CONSULTA_SUMA])
        r = df.groupby(CONSULTA_GRUPO)[CONSULTA_SUMA].sum()
        return {"grupos": len(r), "total": round(float(r.sum()), 2)}


def pandas_pyarrow(escenario, ruta, salida):
    return pandas(escenario, ruta, salida, motor_pyarrow=True)


# --- Polars -----------------------------------------------------------------------


def _polars_metricas(df):
    import polars as pl

    m = {"filas": df.height, "columnas": df.width}
    if COL_CODIGO in df.columns:
        col = df[COL_CODIGO]
        m["codigo_tipo"] = str(col.dtype)
        m["codigo_con_ceros"] = int(col.cast(pl.Utf8).str.starts_with("0").sum())
    if COL_ALFANUM in df.columns:
        m["alfanum_tipo"] = str(df[COL_ALFANUM].dtype)
        m["alfanum_nulos"] = int(df[COL_ALFANUM].null_count())
    return m


def _polars_schema(ruta):
    import polars as pl

    mapa = {"texto": pl.Utf8, "entero": pl.Int64, "decimal": pl.Float64}
    return {c: mapa[t] for c, t in esquema(ruta).items()}


def polars(escenario, ruta, salida):
    import polars as pl

    if escenario == "A":
        return _polars_metricas(pl.read_csv(ruta))
    if escenario == "B":
        return _polars_metricas(
            pl.read_csv(ruta, schema_overrides=_polars_schema(ruta))
        )
    if escenario == "C":
        # Streaming: no materializa la tabla completa en memoria.
        pl.scan_csv(ruta, schema_overrides=_polars_schema(ruta)).sink_parquet(salida)
        return {
            "filas": pl.scan_parquet(salida).select(pl.len()).collect().item(),
            "parquet_bytes": _tamano(salida),
        }
    if escenario == "D":
        r = (
            pl.scan_parquet(ruta)
            .group_by(CONSULTA_GRUPO)
            .agg(pl.col(CONSULTA_SUMA).sum())
            .collect()
        )
        return {"grupos": r.height, "total": round(float(r[CONSULTA_SUMA].sum()), 2)}


# --- DuckDB -----------------------------------------------------------------------


def _duckdb_metricas(con):
    cols = [r[0] for r in con.execute("DESCRIBE t").fetchall()]
    tipos = dict(
        con.execute("SELECT column_name, column_type FROM (DESCRIBE t)").fetchall()
    )
    m = {
        "filas": con.execute("SELECT count(*) FROM t").fetchone()[0],
        "columnas": len(cols),
    }
    if COL_CODIGO in cols:
        m["codigo_tipo"] = tipos[COL_CODIGO]
        m["codigo_con_ceros"] = con.execute(
            f"SELECT count(*) FROM t WHERE CAST({COL_CODIGO} AS VARCHAR) LIKE '0%'"
        ).fetchone()[0]
    if COL_ALFANUM in cols:
        m["alfanum_tipo"] = tipos[COL_ALFANUM]
        m["alfanum_nulos"] = con.execute(
            f"SELECT count(*) FROM t WHERE {COL_ALFANUM} IS NULL"
        ).fetchone()[0]
    return m


def _duckdb_tipos(ruta):
    mapa = {"texto": "VARCHAR", "entero": "BIGINT", "decimal": "DOUBLE"}
    pares = ", ".join(f"'{c}': '{mapa[t]}'" for c, t in esquema(ruta).items())
    return "{" + pares + "}"


def _duckdb_opciones(ruta):
    # Dialecto explícito: el MEF publica comillas sin escapar dentro de algunos
    # valores (ej. "FOLKLORE "J.M.A""), que hacen fallar la detección automática.
    return (
        "delim=',', quote='\"', escape='\"', header=true, strict_mode=false, "
        f"types={_duckdb_tipos(ruta)}"
    )


def duckdb(escenario, ruta, salida):
    import duckdb as ddb

    con = ddb.connect()
    if escenario == "A":
        con.execute(f"CREATE TABLE t AS SELECT * FROM read_csv('{ruta}')")
        return _duckdb_metricas(con)
    if escenario == "B":
        con.execute(
            f"CREATE TABLE t AS SELECT * FROM read_csv('{ruta}', {_duckdb_opciones(ruta)})"
        )
        return _duckdb_metricas(con)
    if escenario == "C":
        con.execute(
            f"COPY (SELECT * FROM read_csv('{ruta}', {_duckdb_opciones(ruta)})) TO '{salida}' (FORMAT parquet)"
        )
        return {
            "filas": con.execute(f"SELECT count(*) FROM '{salida}'").fetchone()[0],
            "parquet_bytes": _tamano(salida),
        }
    if escenario == "D":
        r = con.execute(
            f"SELECT {CONSULTA_GRUPO}, sum({CONSULTA_SUMA}) s FROM '{ruta}' GROUP BY 1"
        ).fetchall()
        return {"grupos": len(r), "total": round(float(sum(x[1] or 0 for x in r)), 2)}


# --- PySpark ----------------------------------------------------------------------


def _spark():
    from pyspark.sql import SparkSession

    return (
        SparkSession.builder.master("local[*]")
        .appName("perudatos-benchmark")
        .config("spark.driver.memory", "8g")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )


def _spark_metricas(df):
    from pyspark.sql import functions as F

    df = df.cache()
    m = {"filas": df.count(), "columnas": len(df.columns)}
    tipos = dict(df.dtypes)
    if COL_CODIGO in df.columns:
        m["codigo_tipo"] = tipos[COL_CODIGO]
        m["codigo_con_ceros"] = df.filter(
            F.col(COL_CODIGO).cast("string").startswith("0")
        ).count()
    if COL_ALFANUM in df.columns:
        m["alfanum_tipo"] = tipos[COL_ALFANUM]
        m["alfanum_nulos"] = df.filter(F.col(COL_ALFANUM).isNull()).count()
    return m


def _spark_schema(ruta):
    from pyspark.sql import types as T

    mapa = {"texto": T.StringType(), "entero": T.LongType(), "decimal": T.DoubleType()}
    return T.StructType([T.StructField(c, mapa[t]) for c, t in esquema(ruta).items()])


def pyspark(escenario, ruta, salida, spark=None):
    from pyspark.sql import functions as F

    spark = spark or _spark()
    if escenario == "A":
        return _spark_metricas(spark.read.csv(ruta, header=True))
    if escenario == "B":
        return _spark_metricas(
            spark.read.csv(ruta, header=True, schema=_spark_schema(ruta))
        )
    if escenario == "C":
        spark.read.csv(ruta, header=True, schema=_spark_schema(ruta)).write.mode(
            "overwrite"
        ).parquet(salida)
        return {
            "filas": spark.read.parquet(salida).count(),
            "parquet_bytes": _tamano(salida),
        }
    if escenario == "D":
        r = (
            spark.read.parquet(ruta)
            .groupBy(CONSULTA_GRUPO)
            .agg(F.sum(CONSULTA_SUMA).alias("s"))
            .collect()
        )
        return {"grupos": len(r), "total": round(float(sum(x["s"] or 0 for x in r)), 2)}


# --- Utilidades -------------------------------------------------------------------


def _tamano(ruta):
    if os.path.isdir(ruta):
        return sum(
            os.path.getsize(os.path.join(d, f))
            for d, _, fs in os.walk(ruta)
            for f in fs
        )
    return os.path.getsize(ruta)


def limpiar(ruta):
    if os.path.isdir(ruta):
        shutil.rmtree(ruta)
    elif os.path.exists(ruta):
        os.remove(ruta)


MOTORES = {
    "pandas": pandas,
    "pandas-pyarrow": pandas_pyarrow,
    "polars": polars,
    "duckdb": duckdb,
    "pyspark": pyspark,
}
