# Guía del módulo `perudatos.mef`

Referencia de `perudatos.mef`, que lee los CSV del Portal de Datos Abiertos del MEF. Para empezar, mira el [README](../README.md).

## Alcance

`mef.read()` recibe la URL de un CSV del [Portal de Datos Abiertos del MEF](https://datosabiertos.mef.gob.pe) o la ruta a uno local. Lo descarga, guarda una copia en caché y aplica las reglas del MEF. Devuelve un DataFrame de pandas (o de Polars) con tipos correctos y registra cada cambio, que se consulta con `mef.changes()`.

El módulo no busca archivos. Para encontrar la URL de un archivo, usa [Datero](https://datero-hub.com) o el portal del MEF.

## Funciones

| función | devuelve |
|---|---|
| `read(source, *, columns=None, filters=None, raw=False, blanks_as_null=True, clean_text=False, backend="pandas")` | DataFrame de pandas, o de Polars con `backend="polars"` |
| `summary(data)` | DataFrame con una fila por columna; acepta un DataFrame (pandas o Polars) o la URL o ruta de un archivo |
| `changes(source, *, blanks_as_null=True, clean_text=False)` | DataFrame con una fila por cambio: columna, regla, filas afectadas y descripción |

- `source` es una URL del MEF o la ruta a un CSV local.
- `columns` trae solo esas columnas. Los nombres van en mayúsculas, como en el archivo.
- `filters` acepta un valor (`{"MES_EJE": 12}`) o una lista de valores (`{"MES_EJE": [1, 2, 3]}`) por columna; las filas deben cumplir todas las condiciones.
- `raw=True` lee sin transformaciones, con todas las columnas como texto, para comparar con el archivo original.
- `blanks_as_null=False` conserva los vacíos (`""` y `" "`) como texto.
- `clean_text=True` quita los espacios al inicio y al final del texto y cambia el espacio duro (`\xa0`) por uno normal.
- Si una tabla no va a entrar en la memoria del equipo, `read` lo avisa antes de cargarla y sugiere usar `columns` o `filters`.
- `changes` recibe las mismas opciones que la lectura que quieres revisar. Cuenta las filas de todo el archivo, aunque la lectura haya usado `columns` o `filters`.
- `summary` con una URL o ruta recorre todo el archivo sin cargarlo en memoria; en ese caso, `unique` es aproximado.

Con un archivo grande, `read` muestra lo mismo que con uno chico. Con `2026-Gasto-Diario.csv` (9.4 GB):

```
Listo: 10 973 623 filas y 63 columnas.
Cambios: 9 columnas convertidas a número o fecha, 23 261 358 vacíos a nulo. Detalle: mef.changes(url)
```

### Ejemplo de `mef.summary()`

Con `DETALLE_INVERSIONES.csv` (algunas filas y columnas):

```
          column           type  nulls  pct_nulls                 min                 max  leading_zeros        total
        SEC_EJEC          texto      5        0.0                 100                 999              0          NaN
FECHA_VIABILIDAD   fecha y hora    236        0.2 2001-08-15 00:00:00 2026-12-08 00:00:00           <NA>          NaN
    MONTO_VIABLE número decimal    244        0.2                0.00      30552699580.07           <NA> 1.101564e+12
    ANIO_PROCESO  número entero      0        0.0                2026                2026           <NA>          NaN
```

`leading_zeros` cuenta los códigos que empiezan con cero y `total` suma las columnas de montos.

## Qué hace con los datos

El módulo corrige lo que impide leer bien los datos y no toca el contenido del texto salvo que se pida. Cada cambio aparece en `mef.changes(url)` con el número de filas afectadas.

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

### Problemas conocidos del origen

El módulo no corrige:

- `Ñ` publicada como `¥` en algunos nombres (`BA¥OS DEL INCA`).
- Códigos con relleno `"0"` donde falta el dato.
- En `DETALLE_INVERSIONES.csv`: coordenadas fuera del Perú (22 680 valores de `LONGITUD` y 180 de `LATITUD`), ubigeos incompletos (`"99"`, `"01"`) y valores imposibles en `AVANCE_FISICO` (hasta 217 378 466) y `NUM_HABITANTES_BENEF` (hasta 856 926 112).

## Caché

La primera vez que lees un link, `perudatos` descarga el archivo con una barra de progreso y guarda una copia en tu disco, en formato Parquet: todas las columnas como texto, tal como vienen en el CSV. Después borra el CSV. La copia ocupa mucho menos que el CSV ([cuánto](../BENCHMARKS.md)). Queda guardada aunque cierres Python o apagues la computadora.

Las siguientes veces que lees el mismo link, `perudatos` le pregunta al servidor del MEF si el archivo cambió desde tu descarga, con la huella de la versión que guardó (`ETag` y `Last-Modified`). La consulta tarda menos de un segundo y no descarga datos.

| situación | qué hace `mef.read(url)` |
|---|---|
| primera vez con ese link | descarga el archivo y guarda la copia |
| el archivo no cambió | no descarga nada y lee la copia |
| el MEF actualizó el archivo | lo descarga completo otra vez y reemplaza la copia (el MEF solo publica el archivo entero, no la parte que cambió) |
| sin internet, con copia | lee la copia y avisa que puede no tener los últimos cambios |
| sin internet, sin copia | error que explica que no hay conexión |
| la descarga se cortó | al volver a ejecutar, continúa desde donde quedó |
| ruta a un CSV local | lo lee directo, sin guardar copia |

Las reglas de cada fuente se aplican al leer la copia, no al guardarla. Por eso `raw=True` y las versiones nuevas del paquete no obligan a descargar de nuevo.

**Cuándo cambian los archivos.** Los del año en curso (por ejemplo, `2026-Gasto-FONDES.csv`) se actualizan seguido, a veces el mismo día. Los de años cerrados (`2023-Gasto.csv`) casi nunca cambian: en la práctica se descargan una vez.

**Tiempos con `2026-Gasto-Diario.csv`** (medidos el 2026-12-15, mediana de 3 salvo la descarga y la conversión):

| paso | primera lectura | lecturas siguientes |
|---|---|---|
| consultar al servidor | — | menos de 1 s |
| descargar 9.4 GB | ~8.4 min (a ~19 MB/s) | — |
| convertir a Parquet | 3 s | — |
| analizar la tabla (comprobar reglas y contar filas afectadas) | menos de 1 s | — (se guarda con la copia) |
| cargar la tabla completa en pandas | 4 s | 4 s, o menos con `columns=` o `filters=` |

Con un archivo chico como `2026-Gasto-FONDES.csv` (962 KB), todo toma menos de un segundo. La comparación con leer el CSV directo con pandas está en [BENCHMARKS.md](../BENCHMARKS.md).

**Dónde se guarda.** En la carpeta de caché del sistema: `~/Library/Caches/perudatos` en macOS, `~/.cache/perudatos` en Linux y `%LOCALAPPDATA%\perudatos\Cache` en Windows. La variable de entorno `PERUDATOS_CACHE` cambia la ubicación. Cada link tiene su propia copia. Para liberar espacio o forzar una descarga nueva, borra la carpeta.
