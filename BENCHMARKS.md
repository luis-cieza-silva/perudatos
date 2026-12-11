# Benchmarks

Dos mediciones con archivos del Portal de Datos Abiertos del MEF: `mef.read` frente a leer el CSV directo con pandas, y cinco motores de lectura leyendo los mismos archivos. Las tablas completas están en [`benchmark/resultados/resumen.md`](benchmark/resultados/resumen.md) y el método en [`benchmark/README.md`](benchmark/README.md).

Máquina: Apple M5 Pro, 15 núcleos, 24 GB de RAM, Python 3.12. Versiones: pandas 3.1, pyarrow 26.0, Polars 2.2, DuckDB 2.0 y PySpark 4.3. Los tamaños usan unidades de 1024 bytes (1 GB = 1024 MB).

## Archivos medidos

| archivo | tamaño | filas | columnas |
|---|---|---|---|
| `2026-Gasto-FONDES.csv` | 962 KB | 1 166 | 53 |
| `2022-Gasto-COVID-19.csv` | 71.8 MB | 77 915 | 63 |
| `2023-Gasto.csv` | 9.1 GB | 10 741 794 | 63 |

## `mef.read` frente a leer el CSV con pandas

Con `2023-Gasto.csv`. La descarga desde el servidor del MEF fue de ~11 MB/s.

| | `pd.read_csv(url)` | descargar a mano y `pd.read_csv(archivo)` | `mef.read(url)` |
|---|---|---|---|
| primera lectura | ~14 min (descarga y lectura) | ~14 min de descarga + 27 s de lectura | ~14 min de descarga + 6 s de conversión y análisis + 8 s de lectura |
| lecturas siguientes | ~14 min: descarga todo otra vez | 27 s | menos de 1 s de consulta al servidor + 8 s |
| si el MEF actualiza el archivo | lo trae, porque siempre descarga | no te enteras: sigues con la copia vieja | lo detecta y lo descarga de nuevo |
| espacio en disco | nada guardado | 9.1 GB | 324 MB |
| códigos con ceros a la izquierda | se pierden en parte: en `PLIEGO`, solo 5 853 de 1 715 302 los conservan | igual | se conservan todos |
| `TIPO_RECURSO` (`"0"`, `"18"`, `"R"`…) | columna con números y texto mezclados (`object`) | igual | texto |
| vacíos `" "` (54 % de `SECTOR` y `PLIEGO`) | quedan como texto; `isna()` no los cuenta | igual | nulos |
| qué se cambió en los datos | no se sabe | no se sabe | `mef.changes(url)` |
| tabla más grande que la memoria | se pone muy lento o se cierra | igual | avisa antes y permite traer una parte con `columns=` o `filters=` |

`pd.read_csv(url, dtype=str)` conserva los ceros, pero deja todo como texto, montos incluidos: hay que convertir cada columna a mano.

El gráfico del README suma 5 lecturas con estos tiempos: 72 min con `pd.read_csv(url)` y 15 min con `mef.read(url)`. El tiempo de cada paso de `mef.read` está en la [guía del módulo MEF](guia/mef.md#caché).

<img src="assets/disco.svg" alt="Espacio en disco: 9.1 GB el CSV, 324 MB la copia de perudatos" width="49%"> <img src="assets/codigos.svg" alt="Códigos de PLIEGO con sus ceros a la izquierda: 0.3 % con pd.read_csv, 100 % con mef.read" width="49%">

## Cinco motores de lectura

`benchmark/` compara pandas, pandas con `engine="pyarrow"`, Polars, DuckDB y PySpark leyendo los mismos CSV. Mide el tiempo, la memoria máxima (RSS del árbol de procesos) y si la lectura es correcta: filas, columnas, ceros a la izquierda y códigos alfanuméricos. Cada medición corre en un proceso aparte y se reporta la mediana de 3 repeticiones.

Escenarios:

- **A. Lectura por defecto:** cada motor infiere los tipos.
- **B. Lectura con esquema:** montos como decimal, año y mes como entero y el resto como texto.
- **C. CSV a Parquet:** el paso que crea el caché.
- **D. Consulta sobre Parquet:** suma de `MONTO_DEVENGADO` por grupo.

Con los dos archivos chicos las diferencias no pesan: pandas, Polars y DuckDB tardan menos de 0.3 s en cualquier escenario, y PySpark entre 1.3 y 2 s, por el costo fijo de cada operación en Spark (sin contar los 2 s de arranque).

### Resultados con `2023-Gasto.csv`

| motor | B: con esquema | C: CSV a Parquet | Parquet resultante | D: consulta |
|---|---|---|---|---|
| pandas | 52.2 s · 12.3 GB | 62.1 s · 12.9 GB | 453 MB | 0.20 s |
| pandas (pyarrow) | 32.9 s · 11.1 GB | 38.5 s · 15.4 GB | 453 MB | 0.19 s |
| Polars | 4.7 s · 9.6 GB | 2.2 s · 2.1 GB | 313 MB | 0.01 s |
| DuckDB | 3.7 s · 8.9 GB | 4.3 s · 6.1 GB | 419 MB | 0.02 s |
| PySpark | 14.0 s · 6.3 GB | 13.1 s · 5.7 GB | 423 MB | 1.88 s |

Tiempo de la operación y memoria máxima. No incluye el arranque del motor, que es de 2 s en PySpark y de menos de 0.3 s en el resto.

El Parquet de Polars en el escenario C (313 MB) guarda los montos como números. La copia en caché de `perudatos` (324 MB) guarda todas las columnas como texto, tal como vienen en el CSV, para aplicar las reglas al leer.

### Qué muestran

- **Sin esquema, ningún motor lee bien los CSV del MEF.** pandas infiere `object` y entero de forma mixta y deja 5 853 códigos con ceros a la izquierda de 1 715 302. Polars infiere `TIPO_RECURSO` como entero y falla al encontrar letras. DuckDB falla con un error de conversión en la línea 2 517 854 y, en otro archivo, detecta mal el separador por las comillas sin escapar. PySpark lee todo como texto. Por eso `perudatos` declara el esquema de cada fuente en lugar de inferirlo.
- **Con esquema, Polars y DuckDB son entre 7 y 14 veces más rápidos que pandas.** Los cinco motores leen las mismas filas y dan el mismo total en la consulta D.
- **Crear el caché es el paso que más pesa.** Polars lo hace en streaming: 2.2 s con 2.1 GB de memoria, frente a 12.9 GB de pandas, y genera el Parquet más chico.
- **Sobre Parquet, cualquier consulta tarda milisegundos**, salvo en PySpark, que tarda casi 2 s.

### Qué motor usar

- **`perudatos` lee con Polars:** crea el caché con la menor memoria y aplica las reglas en segundos. Entrega pandas por defecto porque es lo que usa la mayoría, con los tipos ya resueltos.
- **DuckDB** es una buena alternativa si trabajas con SQL. Con los CSV del MEF necesita declarar el dialecto (`quote`, `escape`, `strict_mode=false`) y los tipos.
- **pandas** sirve para archivos chicos. La mediana de los archivos del MEF es de 15 MB, pero 76 pasan de 1 GB y ahí la memoria supera la de una laptop común. Si lo usas, declara `dtype=str` para los códigos.
- **PySpark** no aporta en una sola máquina: es entre 3 y 6 veces más lento que Polars o DuckDB y requiere Java.
