# Benchmark de lectura

Compara pandas, pandas con motor pyarrow, Polars, DuckDB y PySpark leyendo los mismos CSV del MEF. El resultado decide qué motor usa `perudatos` por dentro.

## Escenarios

| escenario | qué mide |
|---|---|
| A | Lectura con la configuración por defecto de cada motor. Mide además si el resultado es correcto sin ajustes: filas, tipo de una columna de código (`PLIEGO`), si conserva los ceros a la izquierda y si lee el código alfanumérico `TIPO_RECURSO`. |
| B | Lectura con el esquema correcto (`esquema.py`): montos como decimal, año y mes como entero, el resto como texto. |
| C | Conversión de CSV a Parquet con el esquema correcto: el costo de crear el caché. |
| D | Consulta sobre Parquet: devengado total por departamento. Todos los motores leen el mismo Parquet. |

## Método

- Cada medición corre en un proceso nuevo.
- **Tiempo:** solo la operación. El arranque (importar el motor y crear la sesión de Spark) se reporta aparte.
- **Memoria máxima:** RSS de todo el árbol de procesos, muestreado cada 50 ms. Incluye la JVM de Spark.
- Se reporta la mediana de las repeticiones (3 por defecto).
- Una corrida que supera el límite de memoria (20 GB por defecto) o de tiempo (30 min) se detiene y se registra como tal.
- PySpark corre en modo local con `spark.driver.memory=8g`.

## Cómo correrlo

Requisitos: [uv](https://docs.astral.sh/uv/) y Java 17 para PySpark.

```bash
cd benchmark
export JAVA_HOME=/ruta/a/java-17   # macOS con Homebrew: /opt/homebrew/opt/openjdk@17
uv run python correr.py RUTA/archivo1.csv RUTA/archivo2.csv
```

Opciones: `--repeticiones N`, `--motores pandas,polars,...`, `--escenarios A,B`, `--limite-gb N`, `--timeout-s N`.

Los CSV no se incluyen en el repositorio. Archivos usados (Portal de Datos Abiertos del MEF):

- `https://fs.datosabiertos.mef.gob.pe/datastorefiles/2026-Gasto-FONDES.csv` (~1 MB)
- `https://fs.datosabiertos.mef.gob.pe/datastorefiles/2022-Gasto-COVID-19.csv` (~72 MB)
- `https://fs.datosabiertos.mef.gob.pe/datastorefiles/2026-Gasto-Diario.csv` (~9.4 GB)

Los archivos del año en curso cambian con frecuencia; los resultados registran el tamaño en bytes de cada archivo medido.

## Resultados

`resultados/resumen.md` (tabla) y `resultados/*.json` (todas las medidas, la máquina y las versiones).

## Gráficos

```bash
uv run python graficos.py
```

Genera `../assets/tiempo.svg`, `../assets/disco.svg` y `../assets/codigos.svg` con la última corrida de `resultados/`. `tiempo.svg` va en el README y los otros dos en `BENCHMARKS.md`. Los tiempos de lectura y los códigos conservados salen del JSON; la descarga (~8.4 min a ~19 MB/s), la conversión a Parquet y el tamaño de la copia en caché se midieron aparte con `2026-Gasto-Diario.csv` y están como constantes al inicio del script.
