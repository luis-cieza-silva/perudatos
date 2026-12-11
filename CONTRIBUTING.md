# Contribuir a perudatos

Si encuentras un archivo que se lee mal, abre un issue con su URL y lo que esperabas ver. Para cambios de código, lee primero esta guía.

## Preparar el entorno

Requisitos: [uv](https://docs.astral.sh/uv/). uv instala Python y las dependencias en un entorno del proyecto.

```bash
git clone https://github.com/luis-cieza-silva/perudatos.git
cd perudatos
uv sync
```

## Pruebas y lint

Los mismos comandos que corre la CI en cada pull request, con Python 3.11 y 3.13:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Las pruebas usan archivos de muestra pequeños en `tests/datos/` (menos de 1 MB cada uno) y un servidor HTTP local; no descargan nada del MEF. Los archivos de varios GB no van al repositorio.

El benchmark es un proyecto aparte, en `benchmark/`. Cómo correrlo está en [`benchmark/README.md`](benchmark/README.md).

## Proponer una fuente nueva

Abre un issue antes de escribir código, con:

- la entidad y el portal donde publica los archivos;
- dos o tres URLs de ejemplo, de tamaños distintos;
- qué sale mal al leerlos con pandas: códigos sin ceros, montos como texto, fechas, encoding, separador.

Una fuente es un módulo nuevo junto a `mef/`, con su `schema` (columnas, tipos y formato) y su `reader`. Lo común a cualquier archivo va en `core/`; si una fuente necesita algo que `core/` no tiene, se discute en el issue.

## Arquitectura

Un núcleo compartido y un módulo por fuente. El núcleo resuelve lo común a cualquier archivo; cada módulo solo declara las convenciones de su fuente.

```
perudatos/
├── core/            # compartido entre fuentes
│   ├── download     # HTTP con reanudación por rangos (Range), Content-Length y validación por ETag
│   ├── cache        # copia local en Parquet; el archivo se descarga y parsea una sola vez
│   ├── plan         # decide el tipo de cada columna en una pasada y lo aplica con Polars
│   ├── changes      # registro de cada cambio aplicado
│   ├── summary      # resumen por columna de una tabla
│   └── memory       # estimación de memoria antes de cargar
├── mef/
│   ├── schema       # columnas, tipos y formato del MEF
│   └── reader       # read, changes y summary
└── bcrp/
    ├── schema       # códigos, periodicidades y etiquetas de periodo del BCRP
    └── reader       # read: consulta a la API, sin caché
```

Flujo de lectura:

```
URL ─► descarga ─► parseo (dialecto de la fuente) ─► caché (Parquet, texto crudo) ─► reglas de la fuente ─► DataFrame + cambios
                                                            ▲                                  │
                                                            └────── lecturas siguientes ───────┘
```

## Diseño

- **Transformaciones explícitas.** Ningún valor cambia sin quedar registrado en `mef.changes()` (por ejemplo, una columna de códigos leída como texto para conservar ceros a la izquierda, o el conteo de filas con montos vacíos).
- **Modo crudo.** `raw=True` lee sin transformaciones, para comparar con el archivo original.
- **Reglas deterministas.** Las normalizaciones son reglas escritas a mano por fuente; no se usan modelos de IA.
- **Superficie mínima.** Pocas funciones públicas; sin abstracciones que no tengan un uso actual.
- **Archivos grandes.** Pensado para CSV de varios GB en una laptop: lectura columnar, caché en Parquet y descarga reanudable.
- **Idioma.** La API y el código, en inglés, como pandas y Polars. Los mensajes, avisos, errores y la documentación, en español.

## Tecnologías

| área | elección |
|---|---|
| lenguaje | Python |
| motor de lectura | Polars |
| salida por defecto | pandas (con pyarrow) |
| progreso de descarga | tqdm |
| caché | Apache Parquet |
| entorno y empaquetado | uv |
| lint y formato | Ruff |
| pruebas | pytest, con archivos de muestra pequeños |
| CI | GitHub Actions |

Por qué Polars y no otro motor: [BENCHMARKS.md](BENCHMARKS.md#qué-motor-usar).

## Commits y pull requests

- Mensajes de commit con [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`…), en inglés.
- Una pull request por issue, con `Closes #N` en la descripción.
