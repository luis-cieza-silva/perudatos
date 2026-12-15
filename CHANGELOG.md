# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versiones según [Semantic Versioning](https://semver.org/lang/es/).

## [Sin publicar]

### Agregado

- `bcrp.changes()`: lista cada cambio que hace `bcrp.read()` con los mismos argumentos (periodo a fecha, series a número, `n.d.` y texto no numérico a nulo, periodos vacíos quitados), con los valores afectados por serie. El mensaje de `bcrp.read()` termina con la llamada exacta a `bcrp.changes()`.

### Cambiado

- El README presenta el paquete por fuentes y por beneficios frente a pandas, con una sección de uso por módulo. Las reglas del MEF y sus problemas conocidos pasan a `guia/mef.md`, junto al detalle de la caché.
- `BENCHMARKS.md` agrega la lectura de un CSV que ya está en el disco y repite todas las mediciones con `2026-Gasto-Diario.csv` (9.4 GB) en lugar de `2023-Gasto.csv`. Los gráficos del README usan esas mediciones.

## [0.3.0] - 2026-12-11

### Agregado

- Módulo `perudatos.bcrp` con `bcrp.read()`: descarga series de la API de estadísticas del BCRP y devuelve un DataFrame con `periodo` como fecha y una columna numérica por código, en el orden pedido.
  - Inicio y fin como año, mes, trimestre (`"2020-T1"`), día o `datetime.date`; sin fechas, la serie completa sin los periodos vacíos de los extremos.
  - `n.d.` a nulo; años de dos dígitos de las series diarias y trimestrales con su siglo.
  - Errores claros para códigos que no existen, series de distinta periodicidad y meses en series trimestrales.
  - Reintentos cuando el BCRP responde con una página HTML en lugar de los datos.
- Nueva dependencia: `certifi`, para verificar el certificado del BCRP en instalaciones de Python sin su autoridad raíz.

## [0.2.0] - 2026-12-11

### Corregido

- `mef.read()` lee las fechas con formato año-mes-día hora:minuto:segundo (por ejemplo, en `DETALLE_INVERSIONES.csv`) como fecha y hora. Antes quedaban como texto. Cada columna usa el primer formato que cumplen todos sus valores.
- Las columnas `FEC_*` y las que tienen `_FEC_` en el nombre se leen como fechas, igual que `FECHA_*`.
- `UBIGEO` se declara como código: siempre se lee como texto y `mef.summary()` cuenta sus ceros a la izquierda. Antes conservaba los ceros solo si algún valor empezaba con cero.
- `LATITUD` y `LONGITUD` se leen como número decimal. Antes quedaban como texto por tener más de 15 dígitos.

- Las copias en caché de la versión anterior se siguen usando: el paquete vuelve a analizar la tabla, sin descargarla de nuevo.

### Cambiado

- README más corto: qué es, por qué usarlo y cómo empezar. La referencia del módulo pasa a `guia/mef.md`, las mediciones a `BENCHMARKS.md` y la arquitectura a `CONTRIBUTING.md`. Se agrega `CITATION.cff`.
- Los tamaños de la documentación usan unidades de 1024 bytes: la copia en caché de `2023-Gasto.csv` ocupa 324 MB (antes se indicaban 340 MB, en unidades de 1000).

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

[Sin publicar]: https://github.com/luis-cieza-silva/perudatos/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/luis-cieza-silva/perudatos/releases/tag/v0.3.0
[0.2.0]: https://github.com/luis-cieza-silva/perudatos/releases/tag/v0.2.0
[0.1.0]: https://github.com/luis-cieza-silva/perudatos/releases/tag/v0.1.0
