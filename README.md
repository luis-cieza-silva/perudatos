# perudatos

[![PyPI](https://img.shields.io/pypi/v/perudatos)](https://pypi.org/project/perudatos/)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https://raw.githubusercontent.com/luis-cieza-silva/perudatos/main/pyproject.toml)](https://pypi.org/project/perudatos/)
[![CI](https://github.com/luis-cieza-silva/perudatos/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/luis-cieza-silva/perudatos/actions/workflows/ci.yml)
[![Licencia](https://img.shields.io/pypi/l/perudatos)](https://github.com/luis-cieza-silva/perudatos/blob/main/LICENSE)

Lee con una línea los archivos que publican las entidades públicas del Perú. Empieza por los CSV del MEF: montos como números, códigos con sus ceros a la izquierda y una copia local que se actualiza sola cuando el MEF cambia el archivo. También descarga las series estadísticas del BCRP, con fechas reales en lugar de `"Ene.2020"`.

<img src="https://raw.githubusercontent.com/luis-cieza-silva/perudatos/main/assets/tiempo.svg" alt="Tiempo acumulado en 5 lecturas de 2023-Gasto.csv: 72 minutos con pd.read_csv(url), 15 minutos con mef.read(url)" width="100%">

Detalle de las mediciones en [BENCHMARKS.md](https://github.com/luis-cieza-silva/perudatos/blob/main/BENCHMARKS.md).

> **Estado: v0.1.0, primera versión.** Incluye los módulos `perudatos.mef` y `perudatos.bcrp`. Próximas fuentes: SUNAT, INEI. La API puede cambiar hasta la versión 1.0.

## Puntos fuertes

- **Códigos con sus ceros.** Ubigeos, `PLIEGO` y los demás códigos quedan como texto: `081306`, no `81306.0`.
- **Descarga una sola vez.** Guarda una copia comprimida (324 MB en lugar de 9.1 GB) y vuelve a descargar solo si el MEF actualizó el archivo.
- **Tipos correctos sin configurar nada.** Montos como número, años y meses como entero, fechas como fecha y vacíos como nulo.
- **Nada cambia en silencio.** `mef.changes(url)` lista cada cambio y cuántas filas tocó.

Con `pandas`, los códigos pierden los ceros a la izquierda:

```python
import pandas as pd
from perudatos import mef

url = "https://fs.datosabiertos.mef.gob.pe/datastorefiles/DETALLE_INVERSIONES.csv"

pd.read_csv(url)["UBIGEO"].unique()[:6]
# [ 81306.  10401. 100601.  80910. 100801. 160202.]

mef.read(url)["UBIGEO"].unique()[:6]
# ['081306', '010401', '100601', '080910', '100801', '160202']
```

## Instalación

```bash
pip install perudatos
```

Requiere Python 3.11 o superior. Instala Polars, pandas, pyarrow, tqdm y certifi.

## Uso rápido

```python
from perudatos import mef

url = "https://fs.datosabiertos.mef.gob.pe/datastorefiles/DETALLE_INVERSIONES.csv"
inversiones = mef.read(url)

# costo actualizado por departamento, en millones de soles
(inversiones.groupby("DEPARTAMENTO")["COSTO_ACTUALIZADO"].sum() / 1e6).nlargest(3).round(1)
```
```
Descargando DETALLE_INVERSIONES.csv: 100%|██████████| 233M/233M [00:21<00:00, 11.5MB/s]
Listo: 148 561 filas y 68 columnas.
Cambios: 35 columnas convertidas a número o fecha, 1 528 778 vacíos a nulo. Detalle: mef.changes(url)

DEPARTAMENTO
LIMA      240962.9
CUSCO      98435.9
ANCASH     84402.9
Name: COSTO_ACTUALIZADO, dtype: float64
```

`inversiones` es un DataFrame de pandas. Para archivos grandes, trae solo lo que necesitas:

```python
ayacucho = mef.read(
    url,
    columns=["PROVINCIA", "COSTO_ACTUALIZADO"],   # solo estas columnas
    filters={"DEPARTAMENTO": "AYACUCHO"},         # solo estas filas
)

mef.changes(url)                 # qué se cambió y en cuántas filas
mef.summary(inversiones)         # columnas, tipos, vacíos, valores únicos, mínimos y máximos
mef.read(url, raw=True)          # el archivo tal cual, todas las columnas como texto
mef.read(url, backend="polars")  # DataFrame de Polars
```

La API está en inglés, como la de pandas y Polars; los mensajes y errores, en español. Todas las opciones están en la [guía del módulo MEF](https://github.com/luis-cieza-silva/perudatos/blob/main/guia/mef.md).

## Series del BCRP

```python
from perudatos import bcrp

bcrp.read("PN38714BM-PN01273PM", "2020-01", "2024-12")
```
```
Listo: 60 periodos y 2 series (mensual).
  PN38714BM: Balanza comercial - valores FOB (millones US$) - Exportaciones
  PN01273PM: Índice de precios Lima Metropolitana (var% 12 meses) - IPC
Sin cambios en los valores.
```

Una columna `periodo` con fechas y una columna por código, con `n.d.` como nulo. Acepta años, meses, trimestres (`"2020-T1"`) o días, y la serie completa si no se dan fechas. Detalle en la [guía del módulo BCRP](https://github.com/luis-cieza-silva/perudatos/blob/main/guia/bcrp.md).

## Qué corrige en los datos del MEF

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

Problemas conocidos del origen que el paquete no corrige:

- `Ñ` publicada como `¥` en algunos nombres (`BA¥OS DEL INCA`).
- Códigos con relleno `"0"` donde falta el dato.
- En `DETALLE_INVERSIONES.csv`: coordenadas fuera del Perú (22 680 valores de `LONGITUD` y 180 de `LATITUD`), ubigeos incompletos (`"99"`, `"01"`) y valores imposibles en `AVANCE_FISICO` (hasta 217 378 466) y `NUM_HABITANTES_BENEF` (hasta 856 926 112).

## Caché

La primera lectura de un link descarga el archivo y guarda una copia en Parquet en la carpeta de caché del sistema. Las siguientes le preguntan al servidor si el archivo cambió (`ETag` y `Last-Modified`), lo que tarda menos de un segundo, y vuelven a descargar solo si el MEF lo actualizó. La variable de entorno `PERUDATOS_CACHE` cambia la carpeta; para liberar espacio o forzar una descarga nueva, bórrala. Cada situación, los tiempos de cada paso y la carpeta de cada sistema operativo están en la [guía del módulo MEF](https://github.com/luis-cieza-silva/perudatos/blob/main/guia/mef.md#caché).

## Encontrar archivos

`perudatos` no busca archivos ni series. Para encontrar la URL de un archivo o el código de una serie del BCRP sin programar, usa [Datero](https://datero-hub.com), un buscador de datos abiertos del Perú.

## Contribuir

Si encuentras un archivo que se lee mal o tienes una propuesta, abre un issue. Para preparar el entorno, correr las pruebas o proponer una fuente nueva, lee [CONTRIBUTING.md](https://github.com/luis-cieza-silva/perudatos/blob/main/CONTRIBUTING.md).

## Citar

Si usas `perudatos` en un trabajo, cítalo con los datos de [CITATION.cff](https://github.com/luis-cieza-silva/perudatos/blob/main/CITATION.cff). En GitHub, el botón *Cite this repository* da la referencia en APA y BibTeX.

## Licencia

[MIT](https://github.com/luis-cieza-silva/perudatos/blob/main/LICENSE)
