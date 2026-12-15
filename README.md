# perudatos

[![PyPI](https://img.shields.io/pypi/v/perudatos)](https://pypi.org/project/perudatos/)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https://raw.githubusercontent.com/luis-cieza-silva/perudatos/main/pyproject.toml)](https://pypi.org/project/perudatos/)
[![CI](https://github.com/luis-cieza-silva/perudatos/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/luis-cieza-silva/perudatos/actions/workflows/ci.yml)
[![Licencia](https://img.shields.io/pypi/l/perudatos)](https://github.com/luis-cieza-silva/perudatos/blob/main/LICENSE)

**Datos de fuentes peruanas, listos para analizar, en una línea de Python.**

`perudatos` descarga, lee y convierte en tabla los datos que publican las entidades públicas del Perú. Descarga cada archivo una sola vez, lee CSV de varios GB en segundos, resiste las fallas de cada fuente y avisa de todo lo que cambia en los datos. Empieza con el MEF y el BCRP, y cada fuente nueva se suma con la misma forma de uso.

```python
from perudatos import bcrp, mef

#mef
gasto = mef.read("https://fs.datosabiertos.mef.gob.pe/datastorefiles/2026-Gasto-FONDES.csv")

#bcrp
inflacion = bcrp.read("PN01273PM", 2026)
```

| módulo | fuente | qué lee | referencia |
|---|---|---|---|
| `perudatos.mef` | Portal de Datos Abiertos del MEF | archivos CSV, desde su URL o desde tu disco | [guía del módulo MEF](https://github.com/luis-cieza-silva/perudatos/blob/main/guia/mef.md) |
| `perudatos.bcrp` | API de estadísticas del BCRP | series diarias, mensuales, trimestrales y anuales, desde su código | [guía del módulo BCRP](https://github.com/luis-cieza-silva/perudatos/blob/main/guia/bcrp.md) |

> **Estado: v0.4.0.** Incluye los módulos `perudatos.mef` y `perudatos.bcrp`; vendrán más fuentes. La API puede cambiar hasta la versión 1.0.

## Por qué

Analizar el presupuesto público o la inflación del Perú empieza casi siempre igual: horas de preparar datos antes de la primera pregunta.

El CSV del gasto diario de 2026 pesa 9.4 GB. `pd.read_csv(url)` lo descarga entero cada vez que lo lees, y leerlo desde el disco ocupa más de 11 GB de memoria. En los CSV del MEF, los códigos pierden sus ceros (el ubigeo `081306` pasa a `81306.0`) y los vacíos quedan como texto. La API del BCRP responde un JSON que `pd.read_json` no convierte en tabla, con periodos como `"Ene.2026"`, que pandas no entiende, o `"T3.25"`, que pandas convierte sin avisar en el 3 de enero del año 1. A veces, en lugar de los datos, responde una página HTML.

Cada analista resuelve esto por su cuenta, con un script que deja de funcionar cuando la fuente cambia. `perudatos` lo resuelve una vez, fuente por fuente, con pruebas sobre muestras reales de cada una.

| beneficio | qué hace | ejemplo de uso |
|---|---|---|
| **Una línea por fuente** | Descarga, lee y entrega un DataFrame de pandas (o de Polars), con la misma forma de uso en cada fuente | `mef.read(url)`, `bcrp.read("PN01273PM", 2026)` |
| **Descarga una sola vez** | Guarda una copia local comprimida y vuelve a descargar solo si la fuente actualizó el archivo. Comprobarlo tarda menos de un segundo | 5 lecturas de `2026-Gasto-Diario.csv`: 9 min, frente a 44 min con `pd.read_csv(url)`. La copia ocupa 334 MB en lugar de 9.4 GB |
| **Lectura rápida, también de lo que ya descargaste** | Lee y transforma con Polars, también un CSV que ya está en tu disco, y entrega la tabla con sus tipos | `2026-Gasto-Diario.csv` desde el disco: 21 s y 9.2 GB de memoria, frente a 54 s y 12.2 GB con `pd.read_csv` y los tipos declarados a mano |
| **Archivos más grandes que tu memoria** | Estima la memoria antes de cargar una tabla, avisa si no va a entrar y trae solo las columnas y filas que pides | El gasto de Ayacucho dentro de `2026-Gasto-Diario.csv`: 416 156 filas en 3.9 s, con 2 GB de memoria |
| **Tipos correctos sin configurar nada** | Cada fuente tiene reglas escritas a mano para sus códigos, montos, fechas y vacíos. No adivina: los lectores genéricos fallan o leen mal estos archivos | Ubigeo `'081306'`, no `81306.0`. Periodo `"T3.25"` como 2025-07-01 |
| **Resiste las fallas de la fuente** | Retoma una descarga cortada desde donde quedó, revisa el espacio en disco antes de descargar, usa la copia local si no hay internet y reintenta cuando el BCRP responde HTML | Una descarga de 9.4 GB que se corta en el 80 % continúa desde ahí |
| **Detecta lo que la fuente no avisa** | Convierte en errores claros, en español, los casos en que la fuente devuelve datos incompletos sin decirlo | La API del BCRP descarta en silencio las series de otra periodicidad; `bcrp.read` da un error que lo explica |
| **Nada cambia en silencio** | Cada lectura resume lo que cambió en los datos. `changes()`, con los mismos argumentos que `read()`, lo detalla en cualquier fuente, y `raw=True` devuelve el original | `bcrp.changes("PN01273PM", 2026)` lista cada regla, por columna, con los valores que tocó |

<img src="https://raw.githubusercontent.com/luis-cieza-silva/perudatos/main/assets/tiempo.svg?v=2026" alt="Tiempo acumulado en 5 lecturas de 2026-Gasto-Diario.csv: 44 minutos con pd.read_csv(url), 9 minutos con mef.read(url)" width="100%">

Por dentro: Polars para leer y transformar, Parquet para la copia local, peticiones HTTP condicionales (`ETag` y `Last-Modified`) para saber si un archivo cambió y descargas por rangos para retomarlas. Las mediciones están en [BENCHMARKS.md](https://github.com/luis-cieza-silva/perudatos/blob/main/BENCHMARKS.md) y la arquitectura en [CONTRIBUTING.md](https://github.com/luis-cieza-silva/perudatos/blob/main/CONTRIBUTING.md#arquitectura).

## Instalación

```bash
pip install perudatos
```

Requiere Python 3.11 o superior. Instala Polars, pandas, pyarrow, tqdm y certifi.

## Uso

### Archivos del MEF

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

Para archivos grandes, trae solo lo que necesitas:

```python
ayacucho = mef.read(
    url,
    columns=["PROVINCIA", "COSTO_ACTUALIZADO"],   # solo estas columnas
    filters={"DEPARTAMENTO": "AYACUCHO"},         # solo estas filas
)

mef.changes(url)                 # qué se cambió y en cuántas filas
mef.summary(inversiones)         # columnas, tipos, vacíos, valores únicos, mínimos y máximos
mef.read(url, raw=True)          # el archivo tal cual, todas las columnas como texto
mef.read("datos/2026-Gasto-Diario.csv") # un CSV que ya descargaste
```

Las reglas que aplica a cada columna, los problemas conocidos de los archivos y el funcionamiento de la caché están en la [guía del módulo MEF](https://github.com/luis-cieza-silva/perudatos/blob/main/guia/mef.md).

### Series del BCRP

```python
from perudatos import bcrp

bcrp.read("PN38714BM-PN01273PM", "2025-01", "2026-10")
```
```
Listo: 22 periodos y 2 series (mensual).
  PN38714BM: Balanza comercial - valores FOB (millones US$) - Exportaciones
  PN01273PM: Índice de precios Lima Metropolitana (var% 12 meses) - IPC
Sin cambios en los valores. Detalle: bcrp.changes("PN38714BM-PN01273PM", "2025-01", "2026-10")
```

Devuelve una columna `periodo` con fechas y una columna por código, con `n.d.` como nulo. Acepta años, meses, trimestres (`"2026-T1"`) o días, y la serie completa si no se dan fechas. Cada llamada consulta la API: no guarda copia. Todas las opciones y las reglas están en la [guía del módulo BCRP](https://github.com/luis-cieza-silva/perudatos/blob/main/guia/bcrp.md).

## Encontrar archivos

`perudatos` no publica, aloja ni busca datos: lee lo que cada entidad publica, a partir de una URL o un código. Para encontrar la URL de un archivo o el código de una serie del BCRP sin programar, usa [Datero](https://datero-hub.com), un buscador de datos abiertos del Perú.

## Contribuir

Si encuentras un archivo que se lee mal o tienes una propuesta, abre un issue. Para preparar el entorno, correr las pruebas o proponer una fuente nueva, lee [CONTRIBUTING.md](https://github.com/luis-cieza-silva/perudatos/blob/main/CONTRIBUTING.md).

## Citar

Si usas `perudatos` en un trabajo, cítalo con los datos de [CITATION.cff](https://github.com/luis-cieza-silva/perudatos/blob/main/CITATION.cff). En GitHub, el botón *Cite this repository* da la referencia en APA y BibTeX.

## Licencia

[MIT](https://github.com/luis-cieza-silva/perudatos/blob/main/LICENSE)
