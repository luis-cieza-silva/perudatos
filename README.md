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
| motor de lectura | Polars |
| caché | Apache Parquet |
| entorno y empaquetado | uv |
| lint y formato | Ruff |
| pruebas | pytest, con archivos de muestra pequeños |
| CI | GitHub Actions |

## Benchmark

`benchmark/` compara pandas, pandas con `engine="pyarrow"`, Polars, DuckDB y PySpark leyendo los mismos CSV del MEF. Mide el tiempo, la memoria máxima (RSS del árbol de procesos) y si la lectura es correcta: filas, columnas, ceros a la izquierda y códigos alfanuméricos. Cada medición corre en un proceso aparte y se reporta la mediana de 3 repeticiones.

Escenarios:

- **A. Lectura por defecto:** cada motor infiere los tipos.
- **B. Lectura con esquema:** montos como decimal, año y mes como entero y el resto como texto.
- **C. CSV a Parquet:** el paso que crea el caché.
- **D. Consulta sobre Parquet:** suma de `MONTO_DEVENGADO` por grupo.

Máquina: Apple M5 Pro, 15 núcleos, 24 GB de RAM, Python 3.12. Versiones: pandas 3.1, pyarrow 26.0, Polars 2.2, DuckDB 2.0 y PySpark 4.3. El detalle está en `benchmark/resultados/`.

### Resultados con `2023-Gasto.csv` (9.1 GB, 10 741 794 filas, 63 columnas)

| motor | B: con esquema | C: CSV a Parquet | Parquet resultante | D: consulta |
|---|---|---|---|---|
| pandas | 52.2 s · 12.6 GB | 62.1 s · 13.2 GB | 475 MB | 0.20 s |
| pandas (pyarrow) | 32.9 s · 11.4 GB | 38.5 s · 15.8 GB | 475 MB | 0.19 s |
| Polars | 4.7 s · 9.9 GB | 2.2 s · 2.1 GB | 328 MB | 0.01 s |
| DuckDB | 3.7 s · 9.1 GB | 4.3 s · 6.2 GB | 439 MB | 0.02 s |
| PySpark | 14.0 s · 6.5 GB | 13.1 s · 5.9 GB | 443 MB | 1.88 s |

Tiempo de la operación y memoria máxima. No incluye el arranque del motor, que es de 2 s en PySpark y de menos de 0.3 s en el resto.

### Qué muestran

- **Sin esquema, ningún motor lee bien los CSV del MEF.** pandas infiere `object` y entero de forma mixta y deja 5 853 códigos con ceros a la izquierda de 1 715 302. Polars infiere `TIPO_RECURSO` como entero y falla al encontrar letras. DuckDB falla con un error de conversión en la línea 2 517 854 y, en otro archivo, detecta mal el separador por las comillas sin escapar. PySpark lee todo como texto. Por eso `perudatos` declara el esquema de cada fuente en lugar de inferirlo.
- **Con esquema, Polars y DuckDB son entre 7 y 14 veces más rápidos que pandas.** Los cinco motores leen las mismas filas y dan el mismo total en la consulta D.
- **Crear el caché es el paso que más pesa.** Polars lo hace en streaming: 2.2 s con 2.1 GB de memoria, frente a 13.2 GB de pandas, y genera el Parquet más chico.
- **Sobre Parquet, cualquier consulta tarda milisegundos**, salvo en PySpark, que tarda casi 2 s.

### Qué motor usar

- **`perudatos` usa Polars:** crea el caché con la menor memoria y no depende de pandas ni de pyarrow. Pesa 154 MB instalado.
- **DuckDB** es una buena alternativa si trabajas con SQL. Con los CSV del MEF necesita declarar el dialecto (`quote`, `escape`, `strict_mode=false`) y los tipos.
- **pandas** sirve para archivos chicos. La mediana de los archivos del MEF es de 15 MB, pero 76 pasan de 1 GB y ahí la memoria supera la de una laptop común. Si lo usas, declara `dtype=str` para los códigos.
- **PySpark** no aporta en una sola máquina: es entre 3 y 6 veces más lento que Polars o DuckDB y requiere Java.

## Encontrar archivos

`perudatos` no busca archivos. Para encontrar la URL de un archivo sin programar, usa [Datero](https://datero-hub.com), un buscador de datos abiertos del Perú.

## Contribuir

Si encuentras un archivo que se lee mal o tienes una propuesta, abre un issue.

## Licencia

[MIT](LICENSE)
