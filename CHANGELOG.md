# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versiones según [Semantic Versioning](https://semver.org/lang/es/).

## [Sin publicar]

### Corregido

- `mef.read()` lee las fechas con formato año-mes-día hora:minuto:segundo (por ejemplo, en `DETALLE_INVERSIONES.csv`) como fecha y hora. Antes quedaban como texto. Cada columna usa el primer formato que cumplen todos sus valores.
- Las columnas `FEC_*` y las que tienen `_FEC_` en el nombre se leen como fechas, igual que `FECHA_*`.
- `UBIGEO` se declara como código: siempre se lee como texto y `mef.summary()` cuenta sus ceros a la izquierda. Antes conservaba los ceros solo si algún valor empezaba con cero.
- `LATITUD` y `LONGITUD` se leen como número decimal. Antes quedaban como texto por tener más de 15 dígitos.

## [0.1.0] - 2026-12-11

Primera versión, con el módulo `perudatos.mef` para los CSV del Portal de Datos Abiertos del MEF.

### Agregado

- `mef.read()`: lee un CSV del MEF desde su URL o desde una ruta local y devuelve un DataFrame de pandas (o de Polars con `backend="polars"`).
  - Códigos como texto con sus ceros a la izquierda y letras, montos como `float64`, `ANO_EJE` y `MES_EJE` como enteros y `FECHA_*` como fechas.
  - Columnas desconocidas como número solo si ningún valor cambia; si no, como texto.
  - Vacíos (`""` y `" "`) a nulo, salvo con `blanks_as_null=False`.
  - Limpieza básica de texto opcional con `clean_text=True`.
  - `columns=` y `filters=` para traer solo una parte del archivo.
  - `raw=True` para leer el archivo tal cual, todo como texto.
  - Aviso cuando la tabla no va a entrar en la memoria del equipo.
- `mef.changes()`: lista cada cambio que hace la lectura, con las filas afectadas.
- `mef.summary()`: una fila por columna con tipo, nulos, valores únicos, mínimo, máximo, códigos con ceros a la izquierda y totales de montos.
- Descarga con barra de progreso, reanudación por `Range` y verificación de tamaño.
- Caché en Parquet en la carpeta de caché del sistema (`PERUDATOS_CACHE` la cambia), validado con `ETag` y `Last-Modified` en cada lectura y usable sin conexión.
- Mensajes y errores en español.

[0.1.0]: https://github.com/luis-cieza-silva/perudatos/releases/tag/v0.1.0
