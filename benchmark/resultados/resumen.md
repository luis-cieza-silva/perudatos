# Resultados del benchmark

Fecha: 2026-12-15T02:56:03. Máquina: Apple M5 Pro, 15 núcleos, 24.0 GB RAM, Darwin 27.2.0, Python 3.12.13.
Versiones: pandas 3.1.2, pyarrow 26.0.1, polars 2.2.0, duckdb 2.0.1, pyspark 4.3.0, java openjdk version "17.0.21.1" 2026-11-17.

## Archivos

| archivo | tamaño | filas | columnas |
|---|---|---|---|
| 2026-Gasto-FONDES.csv | 962.1 KB | 1 166 | 53 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | 77 915 | 63 |
| 2026-Gasto-Diario.csv | 9.4 GB | 10 973 623 | 63 |

## Mediciones

Mediana de las repeticiones. Tiempo = solo la operación; arranque = importar el motor y crear la sesión.

| archivo | tamaño | escenario | motor | tiempo (s) | arranque (s) | memoria máx. (MB) | resultado |
|---|---|---|---|---|---|---|---|
| 2026-Gasto-FONDES.csv | 962.1 KB | A | pandas | 0.00 | 0.15 | 92 | filas=1166, columnas=53, codigo_tipo=str, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | A | pandas-pyarrow | 0.01 | 0.16 | 104 | filas=1166, columnas=53, codigo_tipo=str, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | A | polars | 0.00 | 0.05 | 65 | filas=1166, columnas=53, codigo_tipo=String, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | A | duckdb | 0.04 | 0.04 | 58 | filas=1166, columnas=53, codigo_tipo=VARCHAR, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | A | pyspark | 1.46 | 1.93 | 609 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | B | pandas | 0.01 | 0.15 | 102 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | B | pandas-pyarrow | 0.01 | 0.16 | 104 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | B | polars | 0.00 | 0.05 | 77 | filas=1166, columnas=53, codigo_tipo=String, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | B | duckdb | 0.02 | 0.04 | 66 | filas=1166, columnas=53, codigo_tipo=VARCHAR, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | B | pyspark | 1.41 | 1.97 | 594 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | 962.1 KB | C | pandas | 0.01 | 0.17 | 101 | filas=1166, parquet_bytes=94097 |
| 2026-Gasto-FONDES.csv | 962.1 KB | C | pandas-pyarrow | 0.01 | 0.16 | 106 | filas=1166, parquet_bytes=94097 |
| 2026-Gasto-FONDES.csv | 962.1 KB | C | polars | 0.01 | 0.05 | 75 | filas=1166, parquet_bytes=68978 |
| 2026-Gasto-FONDES.csv | 962.1 KB | C | duckdb | 0.02 | 0.04 | 68 | filas=1166, parquet_bytes=87301 |
| 2026-Gasto-FONDES.csv | 962.1 KB | C | pyspark | 1.72 | 2.08 | 616 | filas=1166, parquet_bytes=79475 |
| 2026-Gasto-FONDES.csv | 962.1 KB | D | pandas | 0.01 | 0.16 | 104 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | 962.1 KB | D | pandas-pyarrow | 0.01 | 0.16 | 104 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | 962.1 KB | D | polars | 0.00 | 0.05 | 68 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | 962.1 KB | D | duckdb | 0.01 | 0.04 | 56 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | 962.1 KB | D | pyspark | 1.58 | 1.91 | 603 | grupos=23, total=86016500.7 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | A | pandas | 0.03 | 0.15 | 298 | filas=77915, columnas=63, codigo_tipo=int64, codigo_con_ceros=13177, alfanum_tipo=str, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | A | pandas-pyarrow | 0.03 | 0.15 | 348 | filas=77915, columnas=63, codigo_tipo=int64, codigo_con_ceros=13177, alfanum_tipo=str, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | A | polars | - | - | 110 | ComputeError: could not parse `"A"` as dtype `i64` at column 'TIPO_RECURSO' (column number 42) |
| 2022-Gasto-COVID-19.csv | 71.8 MB | A | duckdb | 0.06 | 0.03 | 87 | filas=77915, columnas=1 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | A | pyspark | 2.21 | 1.96 | 1867 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | B | pandas | 0.20 | 0.16 | 284 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | B | pandas-pyarrow | 0.03 | 0.16 | 337 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | B | polars | 0.02 | 0.05 | 56 | filas=77915, columnas=63, codigo_tipo=String, codigo_con_ceros=27823, alfanum_tipo=String, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | B | duckdb | 0.14 | 0.04 | 280 | filas=77915, columnas=63, codigo_tipo=VARCHAR, codigo_con_ceros=27823, alfanum_tipo=VARCHAR, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | B | pyspark | 2.19 | 2.08 | 1400 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | C | pandas | 0.28 | 0.16 | 285 | filas=77915, parquet_bytes=2213325 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | C | pandas-pyarrow | 0.12 | 0.15 | 352 | filas=77915, parquet_bytes=2213325 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | C | polars | 0.03 | 0.05 | 135 | filas=77915, parquet_bytes=1528339 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | C | duckdb | 0.14 | 0.04 | 411 | filas=77915, parquet_bytes=2074698 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | C | pyspark | 2.14 | 1.95 | 1406 | filas=77915, parquet_bytes=2613213 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | D | pandas | 0.01 | 0.16 | 109 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | D | pandas-pyarrow | 0.02 | 0.16 | 109 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | D | polars | 0.00 | 0.05 | 81 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | D | duckdb | 0.01 | 0.04 | 56 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | 71.8 MB | D | pyspark | 1.56 | 1.93 | 595 | grupos=25, total=5300984618.76 |
| 2026-Gasto-Diario.csv | 9.4 GB | A | pandas | 27.54 | 0.25 | 12134 | filas=10973623, columnas=63, codigo_tipo=object, codigo_con_ceros=37, alfanum_tipo=object, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | A | pandas-pyarrow | 17.83 | 0.25 | 11930 | filas=10973623, columnas=63, codigo_tipo=str, codigo_con_ceros=1861543, alfanum_tipo=str, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | A | polars | 4.71 | 0.09 | 9705 | filas=10973623, columnas=63, codigo_tipo=Int64, codigo_con_ceros=0, alfanum_tipo=String, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | A | duckdb | - | - | 3729 | ConversionException: Conversion Error: CSV Error on Line: 2540737 |
| 2026-Gasto-Diario.csv | 9.4 GB | A | pyspark | 15.59 | 2.49 | 7038 | filas=10973623, columnas=63, codigo_tipo=string, codigo_con_ceros=1861543, alfanum_tipo=string, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | B | pandas | 53.85 | 0.28 | 12474 | filas=10973623, columnas=63, codigo_tipo=string, codigo_con_ceros=1861543, alfanum_tipo=string, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | B | pandas-pyarrow | 35.36 | 0.32 | 11410 | filas=10973623, columnas=63, codigo_tipo=string, codigo_con_ceros=1861543, alfanum_tipo=string, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | B | polars | 5.00 | 0.08 | 10065 | filas=10973623, columnas=63, codigo_tipo=String, codigo_con_ceros=1861543, alfanum_tipo=String, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | B | duckdb | 3.94 | 0.05 | 8657 | filas=10973623, columnas=63, codigo_tipo=VARCHAR, codigo_con_ceros=1861543, alfanum_tipo=VARCHAR, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | B | pyspark | 16.05 | 2.65 | 6043 | filas=10973623, columnas=63, codigo_tipo=string, codigo_con_ceros=1861543, alfanum_tipo=string, alfanum_nulos=0 |
| 2026-Gasto-Diario.csv | 9.4 GB | C | pandas | 67.28 | 0.27 | 13339 | filas=10973623, parquet_bytes=491418565 |
| 2026-Gasto-Diario.csv | 9.4 GB | C | pandas-pyarrow | 43.03 | 0.31 | 13307 | filas=10973623, parquet_bytes=491361512 |
| 2026-Gasto-Diario.csv | 9.4 GB | C | polars | 2.37 | 0.05 | 2098 | filas=10973623, parquet_bytes=337987532 |
| 2026-Gasto-Diario.csv | 9.4 GB | C | duckdb | 4.70 | 0.06 | 7052 | filas=10973623, parquet_bytes=452785274 |
| 2026-Gasto-Diario.csv | 9.4 GB | C | pyspark | 13.52 | 2.54 | 5360 | filas=10973623, parquet_bytes=457622989 |
| 2026-Gasto-Diario.csv | 9.4 GB | D | pandas | 0.20 | 0.15 | 834 | grupos=25, total=252869221943.58 |
| 2026-Gasto-Diario.csv | 9.4 GB | D | pandas-pyarrow | 0.19 | 0.15 | 836 | grupos=25, total=252869221943.58 |
| 2026-Gasto-Diario.csv | 9.4 GB | D | polars | 0.01 | 0.05 | 52 | grupos=25, total=252869221943.58 |
| 2026-Gasto-Diario.csv | 9.4 GB | D | duckdb | 0.02 | 0.03 | 114 | grupos=25, total=252869221943.58 |
| 2026-Gasto-Diario.csv | 9.4 GB | D | pyspark | 1.88 | 2.02 | 1141 | grupos=25, total=252869221943.58 |
