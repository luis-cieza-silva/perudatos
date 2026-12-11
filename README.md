# perudatos

Paquete de Python para la lectura eficiente y la normalización de archivos de fuentes específicas de datos del Estado peruano.

> **Estado: en desarrollo.** Sin versión publicada en PyPI. La arquitectura y la API descritas aquí son una propuesta y pueden cambiar antes de la primera versión.

## Alcance

`perudatos` recibe la URL de un archivo publicado por una entidad pública, lo descarga, lo parsea con un motor columnar y aplica reglas de normalización deterministas por fuente. Devuelve un DataFrame tipado y un reporte de las transformaciones aplicadas.

El paquete no publica, aloja ni cataloga datos.

### Por qué un paquete por fuentes y no un lector genérico

Leer un CSV rápido ya lo resuelven pandas, Polars o DuckDB. Lo que no resuelven es el conocimiento de cada fuente. `perudatos` está hecho para fuentes concretas y codifica sus patrones:

- **Esquemas:** columnas y estructuras de tabla que se repiten entre los archivos de una misma fuente.
- **Tipos:** qué columnas son montos, fechas, años o identificadores, sin depender de la inferencia genérica.
- **Códigos:** ubigeos, códigos presupuestales y otros identificadores que deben conservarse como texto con sus ceros a la izquierda.
- **Formato:** encoding, separador, comillas y representación de vacíos propios de cada portal.
- **Metadatos:** diccionarios de columnas publicados por la fuente, cuando existen y son utilizables.

Un archivo de una fuente soportada se lee con las reglas de esa fuente; la detección automática del núcleo solo cubre lo que esas reglas no fijan.

| módulo | fuente | formato | estado |
|---|---|---|---|
| `perudatos.mef` | Portal de Datos Abiertos del MEF | CSV | en desarrollo |
| `perudatos.sunat` | SUNAT | por definir | planificado |
| `perudatos.inei` | INEI | por definir | planificado |

## Arquitectura

Un núcleo compartido y un módulo por fuente. El núcleo resuelve lo común a cualquier archivo; cada módulo solo declara las convenciones de su fuente.

```
perudatos/
├── nucleo/          # compartido entre fuentes
│   ├── descarga     # HTTP con reanudación por rangos (Range) y verificación de Content-Length
│   ├── cache        # copia local en Parquet; el archivo se descarga y parsea una sola vez
│   ├── deteccion    # encoding, separador, comillas y encabezados
│   ├── reporte      # registro de cada transformación aplicada
│   └── perfil       # resumen estadístico de una tabla
└── mef/             # reglas y convenciones del MEF
```

Flujo de lectura:

```
URL ─► descarga ─► caché (Parquet) ─► parseo ─► reglas de la fuente ─► DataFrame + reporte
                         ▲                                 │
                         └──────── lecturas siguientes ────┘
```

## Diseño

- **Transformaciones explícitas.** Ningún valor cambia sin quedar registrado en el reporte (por ejemplo, una columna de códigos leída como texto para conservar ceros a la izquierda, o el conteo de filas con montos vacíos).
- **Modo crudo.** Lectura sin transformaciones, para comparar con el archivo original.
- **Reglas deterministas.** Las normalizaciones son reglas escritas a mano por fuente; no se usan modelos de IA.
- **Superficie mínima.** Pocas funciones públicas; sin abstracciones que no tengan un uso actual.
- **Archivos grandes.** Pensado para CSV de varios GB en una laptop: lectura columnar, caché en Parquet y descarga reanudable.

## API (propuesta)

```python
from perudatos import mef

df = mef.leer(url)              # DataFrame tipado y normalizado
df = mef.leer(url, crudo=True)  # sin transformaciones
mef.perfil(df)                  # filas, columnas, tipos, nulos, únicos, mínimos y máximos
```

Por definir: el tipo de DataFrame que devuelve `leer`, el formato del reporte y la invalidación del caché cuando la fuente actualiza un archivo.

## Tecnologías

| área | elección |
|---|---|
| lenguaje | Python |
| motor de lectura | por definir entre pandas, Polars, DuckDB y PySpark, según el benchmark |
| caché | Apache Parquet |
| entorno y empaquetado | uv |
| lint y formato | Ruff |
| pruebas | pytest, con archivos de muestra pequeños |
| CI | GitHub Actions |

## Benchmark

La carpeta `benchmark/` contendrá una comparación reproducible de pandas, Polars, DuckDB y PySpark leyendo los mismos CSV: tiempo, memoria máxima y si cada motor lee el archivo correctamente sin ajustes. Los resultados y la máquina usada se publicarán aquí.

## Encontrar archivos

`perudatos` no busca archivos. Para encontrar la URL de un archivo sin programar, usa [Datero](https://datero-hub.com), un buscador de datos abiertos del Perú.

## Contribuir

Si encuentras un archivo que se lee mal o tienes una propuesta, abre un issue.

## Licencia

[MIT](LICENSE)
