# Resultados del benchmark

Fecha: 2026-12-10T20:01:26. Máquina: Apple M5 Pro, 15 núcleos, 24.0 GB RAM, Darwin 27.2.0, Python 3.12.13.
Versiones: pandas 3.1.2, pyarrow 26.0.1, polars 2.2.0, duckdb 2.0.1, pyspark 4.3.0, java openjdk version "17.0.21.1" 2026-11-17.

Mediana de las repeticiones. Tiempo = solo la operación; arranque = importar el motor y crear la sesión.

| archivo | escenario | motor | tiempo (s) | arranque (s) | memoria máx. (MB) | resultado |
|---|---|---|---|---|---|---|
| 2026-Gasto-FONDES.csv | A | pandas | 0.00 | 0.15 | 85 | filas=1166, columnas=53, codigo_tipo=str, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | A | pandas-pyarrow | 0.01 | 0.15 | 83 | filas=1166, columnas=53, codigo_tipo=str, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | A | polars | 0.00 | 0.05 | 78 | filas=1166, columnas=53, codigo_tipo=String, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | A | duckdb | 0.04 | 0.03 | 59 | filas=1166, columnas=53, codigo_tipo=VARCHAR, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | A | pyspark | 1.38 | 1.87 | 589 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | B | pandas | 0.01 | 0.15 | 84 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | B | pandas-pyarrow | 0.01 | 0.15 | 103 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | B | polars | 0.00 | 0.05 | 79 | filas=1166, columnas=53, codigo_tipo=String, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | B | duckdb | 0.02 | 0.03 | 66 | filas=1166, columnas=53, codigo_tipo=VARCHAR, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | B | pyspark | 1.28 | 1.84 | 616 | filas=1166, columnas=53, codigo_tipo=string, codigo_con_ceros=29 |
| 2026-Gasto-FONDES.csv | C | pandas | 0.01 | 0.15 | 104 | filas=1166, parquet_bytes=94097 |
| 2026-Gasto-FONDES.csv | C | pandas-pyarrow | 0.01 | 0.15 | 106 | filas=1166, parquet_bytes=94097 |
| 2026-Gasto-FONDES.csv | C | polars | 0.01 | 0.05 | 77 | filas=1166, parquet_bytes=68978 |
| 2026-Gasto-FONDES.csv | C | duckdb | 0.02 | 0.04 | 68 | filas=1166, parquet_bytes=87301 |
| 2026-Gasto-FONDES.csv | C | pyspark | 1.54 | 1.86 | 610 | filas=1166, parquet_bytes=79475 |
| 2026-Gasto-FONDES.csv | D | pandas | 0.01 | 0.15 | 104 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | D | pandas-pyarrow | 0.01 | 0.15 | 104 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | D | polars | 0.00 | 0.05 | 78 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | D | duckdb | 0.01 | 0.04 | 14 | grupos=23, total=86016500.7 |
| 2026-Gasto-FONDES.csv | D | pyspark | 1.36 | 1.87 | 597 | grupos=23, total=86016500.7 |
| 2022-Gasto-COVID-19.csv | A | pandas | 0.04 | 0.15 | 320 | filas=77915, columnas=63, codigo_tipo=int64, codigo_con_ceros=13177, alfanum_tipo=str, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | A | pandas-pyarrow | 0.03 | 0.15 | 352 | filas=77915, columnas=63, codigo_tipo=int64, codigo_con_ceros=13177, alfanum_tipo=str, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | A | polars | - | - | 127 | ComputeError: could not parse `"A"` as dtype `i64` at column 'TIPO_RECURSO' (column number 42) |
| 2022-Gasto-COVID-19.csv | A | duckdb | 0.05 | 0.03 | 87 | filas=77915, columnas=1 |
| 2022-Gasto-COVID-19.csv | A | pyspark | 2.05 | 1.85 | 1660 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | B | pandas | 0.19 | 0.16 | 290 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | B | pandas-pyarrow | 0.03 | 0.15 | 347 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | B | polars | 0.02 | 0.05 | 128 | filas=77915, columnas=63, codigo_tipo=String, codigo_con_ceros=27823, alfanum_tipo=String, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | B | duckdb | 0.13 | 0.03 | 283 | filas=77915, columnas=63, codigo_tipo=VARCHAR, codigo_con_ceros=27823, alfanum_tipo=VARCHAR, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | B | pyspark | 1.99 | 1.86 | 1562 | filas=77915, columnas=63, codigo_tipo=string, codigo_con_ceros=27823, alfanum_tipo=string, alfanum_nulos=0 |
| 2022-Gasto-COVID-19.csv | C | pandas | 0.27 | 0.15 | 292 | filas=77915, parquet_bytes=2213325 |
| 2022-Gasto-COVID-19.csv | C | pandas-pyarrow | 0.12 | 0.15 | 357 | filas=77915, parquet_bytes=2213325 |
| 2022-Gasto-COVID-19.csv | C | polars | 0.03 | 0.05 | 145 | filas=77915, parquet_bytes=1528339 |
| 2022-Gasto-COVID-19.csv | C | duckdb | 0.14 | 0.03 | 411 | filas=77915, parquet_bytes=2074698 |
| 2022-Gasto-COVID-19.csv | C | pyspark | 2.03 | 1.89 | 1149 | filas=77915, parquet_bytes=2613213 |
| 2022-Gasto-COVID-19.csv | D | pandas | 0.01 | 0.15 | 110 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | D | pandas-pyarrow | 0.01 | 0.15 | 109 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | D | polars | 0.00 | 0.05 | 81 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | D | duckdb | 0.01 | 0.03 | 14 | grupos=25, total=5300984618.76 |
| 2022-Gasto-COVID-19.csv | D | pyspark | 1.36 | 1.90 | 597 | grupos=25, total=5300984618.76 |
| 2023-Gasto.csv | A | pandas | 26.62 | 0.28 | 11538 | filas=10741794, columnas=63, codigo_tipo=object, codigo_con_ceros=5853, alfanum_tipo=object, alfanum_nulos=0 |
| 2023-Gasto.csv | A | pandas-pyarrow | 16.24 | 0.25 | 12188 | filas=10741794, columnas=63, codigo_tipo=str, codigo_con_ceros=1715302, alfanum_tipo=str, alfanum_nulos=0 |
| 2023-Gasto.csv | A | polars | - | - | 554 | ComputeError: could not parse `"R"` as dtype `i64` at column 'TIPO_RECURSO' (column number 42) |
| 2023-Gasto.csv | A | duckdb | - | - | 3848 | ConversionException: Conversion Error: CSV Error on Line: 2517854 |
| 2023-Gasto.csv | A | pyspark | 13.67 | 1.91 | 5190 | filas=10741794, columnas=63, codigo_tipo=string, codigo_con_ceros=1715302, alfanum_tipo=string, alfanum_nulos=0 |
| 2023-Gasto.csv | B | pandas | 52.20 | 0.27 | 12591 | filas=10741794, columnas=63, codigo_tipo=string, codigo_con_ceros=1715302, alfanum_tipo=string, alfanum_nulos=0 |
| 2023-Gasto.csv | B | pandas-pyarrow | 32.92 | 0.29 | 11384 | filas=10741794, columnas=63, codigo_tipo=string, codigo_con_ceros=1715302, alfanum_tipo=string, alfanum_nulos=0 |
| 2023-Gasto.csv | B | polars | 4.72 | 0.08 | 9850 | filas=10741794, columnas=63, codigo_tipo=String, codigo_con_ceros=1715302, alfanum_tipo=String, alfanum_nulos=0 |
| 2023-Gasto.csv | B | duckdb | 3.67 | 0.05 | 9072 | filas=10741794, columnas=63, codigo_tipo=VARCHAR, codigo_con_ceros=1715302, alfanum_tipo=VARCHAR, alfanum_nulos=0 |
| 2023-Gasto.csv | B | pyspark | 14.03 | 2.39 | 6466 | filas=10741794, columnas=63, codigo_tipo=string, codigo_con_ceros=1715302, alfanum_tipo=string, alfanum_nulos=0 |
| 2023-Gasto.csv | C | pandas | 62.05 | 0.26 | 13172 | filas=10741794, parquet_bytes=475293030 |
| 2023-Gasto.csv | C | pandas-pyarrow | 38.52 | 0.30 | 15787 | filas=10741794, parquet_bytes=475279093 |
| 2023-Gasto.csv | C | polars | 2.21 | 0.05 | 2117 | filas=10741794, parquet_bytes=327916923 |
| 2023-Gasto.csv | C | duckdb | 4.31 | 0.04 | 6241 | filas=10741794, parquet_bytes=439055861 |
| 2023-Gasto.csv | C | pyspark | 13.05 | 2.39 | 5855 | filas=10741794, parquet_bytes=443277011 |
| 2023-Gasto.csv | D | pandas | 0.20 | 0.15 | 816 | grupos=25, total=222978740044.15 |
| 2023-Gasto.csv | D | pandas-pyarrow | 0.19 | 0.15 | 829 | grupos=25, total=222978740044.15 |
| 2023-Gasto.csv | D | polars | 0.01 | 0.05 | 59 | grupos=25, total=222978740044.15 |
| 2023-Gasto.csv | D | duckdb | 0.02 | 0.03 | 113 | grupos=25, total=222978740044.14 |
| 2023-Gasto.csv | D | pyspark | 1.88 | 2.03 | 1168 | grupos=25, total=222978740044.15 |
