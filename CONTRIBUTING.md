# Contribuir a perudatos

Si encuentras un archivo o una serie que se lee mal, abre un issue con su URL o código y lo que esperabas ver. Para cambios de código, lee primero esta guía.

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

Las pruebas usan archivos de muestra pequeños en `tests/datos/` (menos de 1 MB cada uno) y un servidor HTTP local que imita a cada fuente; no se conectan al MEF ni al BCRP. Los archivos de varios GB no van al repositorio.

El benchmark es un proyecto aparte, en `benchmark/`. Cómo correrlo está en [`benchmark/README.md`](benchmark/README.md).

## Proponer una fuente nueva

Abre un issue antes de escribir código, con:

- la entidad y el portal o la API donde publica sus datos;
- dos o tres URLs o códigos de ejemplo, de tamaños distintos;
- qué sale mal al leerlos con pandas: códigos sin ceros, montos como texto, fechas, encoding, separador, estructura de la respuesta.

Una fuente es un módulo nuevo junto a `mef/` y `bcrp/`, con su `schema` (columnas, tipos y formato) y su `reader`. Lo común a varias fuentes va en `core/`; si una fuente necesita algo que `core/` no tiene, se discute en el issue.

### Lo que todo módulo ofrece

Para que todas las fuentes se usen igual, cada módulo nuevo trae:

- `read(...)`, que devuelve un DataFrame de pandas, o de Polars con `backend="polars"`, e incluye `raw=True` para leer sin transformaciones, todo como texto.
- `changes(...)`, con los mismos argumentos de la fuente que `read()`, que devuelve un DataFrame con una fila por cambio y las columnas `column`, `rule`, `rows` y `description` (`core/changes.py`).
- Un mensaje al leer: filas o periodos leídos, un resumen de los cambios y la llamada a `changes()` que da el detalle.
- Mensajes y errores en español, que dicen qué hacer.
- Pruebas con muestras reales de la fuente, sin conexión.

## Arquitectura

Un núcleo compartido y un módulo por fuente. El núcleo resuelve lo común a varias fuentes; cada módulo declara las convenciones de la suya.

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
    └── reader       # read y changes: consulta a la API, sin caché
```

Flujo de lectura de un archivo del MEF:

```
URL ─► descarga ─► parseo (dialecto de la fuente) ─► caché (Parquet, texto crudo) ─► reglas de la fuente ─► DataFrame + cambios
                                                            ▲                                  │
                                                            └────── lecturas siguientes ───────┘
```

Flujo de una consulta al BCRP, sin caché porque las respuestas pesan pocos KB:

```
códigos ─► consulta a la API (reintentos si responde HTML) ─► JSON ─► reglas de la fuente ─► DataFrame
```

## Diseño

- **Transformaciones explícitas.** Ningún valor cambia sin quedar registrado en `changes()` (por ejemplo, una columna de códigos leída como texto para conservar ceros a la izquierda, o el conteo de `n.d.` convertidos a nulo). Cada lectura imprime un resumen y la llamada a `changes()` que da el detalle.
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
| certificados HTTPS | certifi |
| caché | Apache Parquet |
| entorno y empaquetado | uv |
| lint y formato | Ruff |
| pruebas | pytest, con archivos de muestra pequeños |
| CI | GitHub Actions |

Por qué Polars y no otro motor: [BENCHMARKS.md](BENCHMARKS.md#qué-motor-usar).

## Commits y pull requests

- Mensajes de commit con [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`…), en inglés.
- Una pull request por issue, con `Closes #N` en la descripción.
