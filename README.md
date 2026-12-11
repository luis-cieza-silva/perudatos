# perudatos

Paquete de Python para la lectura eficiente y la normalización de archivos de fuentes específicas de datos del Estado peruano.

> **Estado: v0.1.0, primera versión.** Incluye el módulo `perudatos.mef`. La API puede cambiar hasta la versión 1.0.

## Instalación

```bash
pip install perudatos
```

Requiere Python 3.11 o superior. Instala Polars, pandas, pyarrow y tqdm.

## Uso rápido

```python
from perudatos import mef

gasto = mef.read("https://fs.datosabiertos.mef.gob.pe/datastorefiles/2026-Gasto-FONDES.csv")
gasto.groupby("DEPARTAMENTO_META_NOMBRE")["MONTO_DEVENGADO"].sum().nlargest(3)
```
```
Descargando 2026-Gasto-FONDES.csv: 100%|██████████| 962k/962k [00:00<00:00, 6.44MB/s]
Listo: 1 166 filas y 53 columnas.
Cambios: 8 columnas convertidas a número o fecha, 7 048 vacíos a nulo. Detalle: mef.changes(url)

DEPARTAMENTO_META_NOMBRE
HUANCAVELICA    22745739.90
AYACUCHO        13460189.98
SAN MARTIN      12536105.73
Name: MONTO_DEVENGADO, dtype: float64
```

## Alcance

`perudatos` recibe la URL de un archivo publicado por una entidad pública, lo descarga, lo parsea con un motor columnar y aplica reglas de normalización deterministas por fuente. Devuelve un DataFrame de pandas (o de Polars) con tipos correctos y registra cada cambio aplicado.

El paquete no publica, aloja ni cataloga datos.

### Por qué un paquete por fuentes y no un lector genérico

Leer un CSV rápido ya lo resuelven pandas, Polars o DuckDB. Lo que no resuelven es el conocimiento de cada fuente. `perudatos` está hecho para fuentes concretas y codifica sus patrones:

- **Esquemas:** columnas y estructuras de tabla que se repiten entre los archivos de una misma fuente.
- **Tipos:** qué columnas son montos, fechas, años o identificadores, sin depender de la inferencia genérica.
- **Códigos:** ubigeos, códigos presupuestales y otros identificadores que deben conservarse como texto con sus ceros a la izquierda.
- **Formato:** encoding, separador, comillas y representación de vacíos propios de cada portal.

Un archivo de una fuente soportada se lee con las reglas de esa fuente. Las columnas que esas reglas no conocen se leen como texto, o como número solo si ningún valor cambia.

| módulo | fuente | formato | estado |
|---|---|---|---|
| `perudatos.mef` | Portal de Datos Abiertos del MEF | CSV | disponible desde v0.1.0 |
| `perudatos.sunat` | SUNAT | por definir | planificado |
| `perudatos.inei` | INEI | por definir | planificado |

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
└── mef/
    ├── schema       # columnas, tipos y formato del MEF
    └── reader       # read, changes y summary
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

## API

La API está en inglés, como la de pandas y Polars. Los mensajes y errores están en español.

```python
from perudatos import mef

url = "https://fs.datosabiertos.mef.gob.pe/datastorefiles/2023-Gasto.csv"
gasto = mef.read(url)
```
```
Descargando 2023-Gasto.csv  ███████░░░  6.1/9.1 GB  · 4 min restantes
Listo: 10 741 794 filas y 63 columnas.
Cambios: 9 columnas convertidas a número o fecha, 23 369 586 vacíos a nulo. Detalle: mef.changes(url)
```

`gasto` es un DataFrame de pandas con los tipos correctos: códigos como texto con sus ceros a la izquierda y montos como números. La siguiente lectura de la misma URL sale del caché, salvo que el MEF haya actualizado el archivo.

```python
# Traer solo una parte del archivo: usa menos memoria y es más rápido
gasto = mef.read(
    url,
    columns=["MES_EJE", "MONTO_DEVENGADO"],                 # solo estas columnas
    filters={"DEPARTAMENTO_EJECUTORA_NOMBRE": "CAJAMARCA"},  # solo estas filas
)
gasto.groupby("MES_EJE")["MONTO_DEVENGADO"].sum()

mef.summary(gasto)               # columnas, tipos, vacíos, valores únicos, mínimos y máximos
mef.changes(url)                 # qué se cambió y en cuántas filas
mef.read(url, raw=True)          # el archivo tal cual, todas las columnas como texto
mef.read(url, clean_text=True)   # además, limpieza básica del texto
mef.read(url, backend="polars")  # DataFrame de Polars
```

| función | devuelve |
|---|---|
| `read(source, *, columns=None, filters=None, raw=False, blanks_as_null=True, clean_text=False, backend="pandas")` | DataFrame de pandas, o de Polars con `backend="polars"` |
| `summary(data)` | DataFrame con una fila por columna; acepta un DataFrame (pandas o Polars) o la URL o ruta de un archivo |
| `changes(source, *, blanks_as_null=True, clean_text=False)` | DataFrame con una fila por cambio: columna, regla, filas afectadas y descripción |

- `source` es una URL del MEF o la ruta a un CSV local.
- `filters` acepta un valor (`{"MES_EJE": 12}`) o una lista de valores (`{"MES_EJE": [1, 2, 3]}`) por columna; las filas deben cumplir todas las condiciones.
- Si una tabla no va a entrar en la memoria del equipo, `read` lo avisa antes de cargarla y sugiere usar `columns` o `filters`.
- `changes` recibe las mismas opciones que la lectura que quieres revisar. Cuenta las filas de todo el archivo, aunque la lectura haya usado `columns` o `filters`.
- `summary` con una URL o ruta recorre todo el archivo sin cargarlo en memoria; en ese caso, `unique` es aproximado.

Ejemplo de `mef.summary()` con `2026-Gasto-FONDES.csv` (algunas filas y columnas):

```
           column           type  nulls  pct_nulls        min         max  leading_zeros       total
          ANO_EJE  número entero      0        0.0       2026        2026           <NA>         NaN
           SECTOR          texto   1132       97.1         26          99              0         NaN
           PLIEGO          texto   1132       97.1        006         461             29         NaN
FECHA_PUBLICACION          fecha      0        0.0 2025-12-04  2026-12-04           <NA>         NaN
DEPARTAMENTO_META          texto      0        0.0          0          25            366         NaN
  MONTO_DEVENGADO número decimal      0        0.0       0.00 13146618.63           <NA>  86016500.7
```

`leading_zeros` cuenta los códigos que empiezan con cero y `total` suma las columnas de montos.

### Qué cambia `read` en los datos del MEF

El paquete corrige lo que impide leer bien los datos y no toca el contenido del texto salvo que se pida. Cada cambio aparece en `mef.changes(url)` con el número de filas afectadas.

| regla | qué hace | cómo controlarla |
|---|---|---|
| formato | UTF-8, separado por comas y entre comillas. Tolera comillas sin escapar dentro de un valor | `raw=True` lo deja todo como texto |
| códigos | `SECTOR`, `PLIEGO`, `META`, ubigeos, `TIPO_RECURSO` y demás códigos se leen como texto, con sus ceros a la izquierda y sus letras. No se rellenan | `raw=True` |
| montos | `MONTO_*`, `MARCO_PRESUPUESTAL` y `SALDO_EJECUCION` como número decimal (`float64`) | `raw=True` |
| años y meses | `ANO_EJE` y `MES_EJE` como enteros. `MES_EJE = 0` es el registro anual | `raw=True` |
| fechas | `FECHA_*`, `FEC_*` y las columnas con `_FEC_` en el nombre como fecha (día/mes/año) o como fecha y hora (año-mes-día hora:minuto:segundo). Cada columna usa el formato que cumplen todos sus valores; si ninguno, queda como texto | `raw=True` |
| coordenadas | `LATITUD` y `LONGITUD` como número decimal (`float64`) | `raw=True` |
| columnas sin regla | Como número solo si todos sus valores son números sin ceros a la izquierda; si no, como texto | `raw=True` |
| vacíos | `""` y `" "` pasan a nulo | `blanks_as_null=False` los conserva |
| texto | Apagada por defecto. Quita espacios al inicio y al final y cambia el espacio duro (`\xa0`) por uno normal | `clean_text=True` la activa |

Problemas conocidos del origen que el paquete no corrige: `Ñ` publicada como `¥` en algunos nombres (`BA¥OS DEL INCA`) y códigos con relleno `"0"` donde falta el dato.

### Caché

El archivo se descarga una vez y se guarda como Parquet en la carpeta de caché del sistema (`~/Library/Caches/perudatos` en macOS, `~/.cache/perudatos` en Linux, `%LOCALAPPDATA%\perudatos\Cache` en Windows). La variable de entorno `PERUDATOS_CACHE` cambia la ubicación. En cada lectura se consulta al servidor con `ETag` y `Last-Modified`; si el archivo cambió, se descarga de nuevo. Sin conexión, se usa la copia local con un aviso. Para liberar espacio, basta con borrar la carpeta.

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

## Benchmark

`benchmark/` compara pandas, pandas con `engine="pyarrow"`, Polars, DuckDB y PySpark leyendo los mismos CSV del MEF. Mide el tiempo, la memoria máxima (RSS del árbol de procesos) y si la lectura es correcta: filas, columnas, ceros a la izquierda y códigos alfanuméricos. Cada medición corre en un proceso aparte y se reporta la mediana de 3 repeticiones.

Escenarios:

- **A. Lectura por defecto:** cada motor infiere los tipos.
- **B. Lectura con esquema:** montos como decimal, año y mes como entero y el resto como texto.
- **C. CSV a Parquet:** el paso que crea el caché.
- **D. Consulta sobre Parquet:** suma de `MONTO_DEVENGADO` por grupo.

Máquina: Apple M5 Pro, 15 núcleos, 24 GB de RAM, Python 3.12. Versiones: pandas 3.1, pyarrow 26.0, Polars 2.2, DuckDB 2.0 y PySpark 4.3. El detalle está en `benchmark/resultados/`.

Archivos medidos, del Portal de Datos Abiertos del MEF:

| archivo | tamaño | filas | columnas |
|---|---|---|---|
| `2026-Gasto-FONDES.csv` | 962 KB | 1 166 | 53 |
| `2022-Gasto-COVID-19.csv` | 71.8 MB | 77 915 | 63 |
| `2023-Gasto.csv` | 9.1 GB | 10 741 794 | 63 |

Con los dos archivos chicos las diferencias no pesan: pandas, Polars y DuckDB tardan menos de 0.3 s en cualquier escenario, y PySpark entre 1.3 y 2 s, por el costo fijo de cada operación en Spark (sin contar los 2 s de arranque). Los resultados de los tres archivos están en `benchmark/resultados/resumen.md`.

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

- **`perudatos` lee con Polars:** crea el caché con la menor memoria y aplica las reglas en segundos. Entrega pandas por defecto porque es lo que usa la mayoría, con los tipos ya resueltos.
- **DuckDB** es una buena alternativa si trabajas con SQL. Con los CSV del MEF necesita declarar el dialecto (`quote`, `escape`, `strict_mode=false`) y los tipos.
- **pandas** sirve para archivos chicos. La mediana de los archivos del MEF es de 15 MB, pero 76 pasan de 1 GB y ahí la memoria supera la de una laptop común. Si lo usas, declara `dtype=str` para los códigos.
- **PySpark** no aporta en una sola máquina: es entre 3 y 6 veces más lento que Polars o DuckDB y requiere Java.

## Encontrar archivos

`perudatos` no busca archivos. Para encontrar la URL de un archivo sin programar, usa [Datero](https://datero-hub.com), un buscador de datos abiertos del Perú.

## Contribuir

Si encuentras un archivo que se lee mal o tienes una propuesta, abre un issue.

## Licencia

[MIT](LICENSE)
