# Guía del módulo `perudatos.bcrp`

Referencia de `perudatos.bcrp`, que descarga series de la [API de estadísticas del BCRP](https://estadisticas.bcrp.gob.pe/estadisticas/series/ayuda/api). Para empezar, mira el [README](../README.md).

## Alcance

`bcrp.read()` recibe uno o varios códigos de serie y, si se quiere, un periodo de inicio y uno de fin. Devuelve un DataFrame con una columna `periodo` (fecha) y una columna numérica por serie.

El módulo no busca series. Para encontrar el código de una serie, usa [Datero](https://datero-hub.com) o el [buscador del BCRP](https://estadisticas.bcrp.gob.pe/estadisticas/series/).

## Uso

```python
from perudatos import bcrp

exportaciones = bcrp.read("PN38714BM", "2020-01", "2024-12")
```
```
Listo: 60 periodos y 1 serie (mensual).
  PN38714BM: Balanza comercial - valores FOB (millones US$) - Exportaciones
Sin cambios en los valores.
```

```python
bcrp.read("PN38714BM-PN01273PM", 2020, 2024)  # varias series, unidas con guiones
bcrp.read(["PN38714BM", "PN01273PM"], 2020)    # o en una lista; sin fin, hasta hoy
bcrp.read("PM40027BA")                         # sin fechas: la serie completa
bcrp.read("PN39030BQ", "2015-T1", "2024-T4")   # trimestres
bcrp.read("PD04721XD", "2024-01-01", "2024-03-31")
bcrp.read("PN38714BM", raw=True)               # la respuesta tal cual, todo como texto
bcrp.read("PN38714BM", backend="polars")       # DataFrame de Polars
```

## `read(codes, start=None, end=None, *, raw=False, backend="pandas")`

- `codes`: un código, varios unidos con `-` o una lista. Mayúsculas o minúsculas. Todas las series deben tener la misma periodicidad.
- `start` y `end`: un año (`2020` o `"2020"`), un mes (`"2020-03"`), un trimestre (`"2020-T1"`), un día (`"2020-03-15"`) o un `datetime.date`. Lo que falta se completa con el primer periodo para el inicio y con el último para el fin: `end=2024` incluye diciembre de 2024. Si se omiten, la serie se pide completa.
- `raw=True`: la respuesta tal como la envía el BCRP, con `periodo` como el texto original (`"Ene.2020"`, `"T1.20"`) y los valores como texto, incluido `"n.d."`.
- `backend`: `"pandas"` o `"polars"`.

Con pandas, los nombres completos de las series quedan en `df.attrs["names"]`, un diccionario `{código: nombre}`.

## Qué hace con los datos

| regla | qué hace | cómo controlarla |
|---|---|---|
| columnas | Una columna por código, en el orden pedido. La API devuelve las series ordenadas por código; el paquete las reordena | — |
| periodo | El texto del BCRP pasa a fecha: el primer día del periodo. `"Ene.2020"` → 2020-01-01, `"T3.98"` → 1998-07-01, `"2024"` → 2024-01-01, `"02.Ene.25"` → 2025-01-02 | `raw=True` |
| años de dos dígitos | Las series diarias y trimestrales traen el año con dos dígitos. El siglo se deduce desde el fin del rango pedido hacia atrás, en orden | `raw=True` |
| valores | Como número decimal (`float64`). `"n.d."` y cualquier otro texto no numérico pasan a nulo; el mensaje dice cuántos | `raw=True` |
| periodos vacíos | Sin `start`, se quitan los periodos sin ningún dato al inicio; sin `end`, los del final. Con fechas explícitas se respeta el rango pedido | indicar `start` y `end` |

## Errores

Los errores están en español y dicen qué hacer:

- **Periodicidades distintas** en una misma llamada (la API del BCRP descarta las que no coinciden con la primera, sin avisar): el error lista qué serie tiene cada periodicidad. Pide cada una por separado.
- **Código que no existe:** el error nombra los códigos que el BCRP no reconoce.
- **Mes en una serie trimestral:** para la API, `"2024-4"` es el cuarto trimestre; en una serie mensual es abril. Para evitar cortes silenciosos, en series trimestrales se pide `"2024-T4"` o una fecha.

## Conexión con el BCRP

- El BCRP responde a veces con una página HTML en lugar de los datos (su red de distribución filtra consultas automáticas). El paquete reintenta hasta 6 veces con pausas cortas antes de dar un error.
- Cada llamada es una consulta nueva: no hay caché. Las respuestas pesan pocos KB; una serie diaria completa tarda unos segundos.
- El certificado del BCRP se verifica con los certificados de [certifi](https://pypi.org/project/certifi/). Algunas instalaciones de Python (por ejemplo, la de uv en macOS) no incluyen la autoridad raíz que usa el BCRP.
