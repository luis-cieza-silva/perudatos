# Guía del módulo `perudatos.mef`

Referencia de `perudatos.mef`, que lee los CSV del Portal de Datos Abiertos del MEF. Para empezar, mira el [README](../README.md).

## Alcance

`perudatos` recibe la URL de un archivo publicado por una entidad pública, lo descarga, lo parsea con un motor columnar y aplica reglas de normalización deterministas por fuente. Devuelve un DataFrame de pandas (o de Polars) con tipos correctos y registra cada cambio aplicado.

El paquete no publica, aloja ni cataloga datos.

### Por qué un paquete por fuentes y no un lector genérico

Leer un CSV rápido ya lo resuelven pandas, Polars o DuckDB. Lo que no resuelven es el conocimiento de cada fuente. `perudatos` está hecho para fuentes concretas y codifica sus patrones:

- **Esquemas:** columnas y estructuras de tabla que se repiten entre los archivos de una misma fuente.
- **Tipos:** qué columnas son montos, fechas, años o identificadores, sin depender de la inferencia genérica.
- **Códigos:** ubigeos, códigos presupuestales y otros identificadores que deben conservarse como texto con sus ceros a la izquierda.
- **Formato:** encoding, separador, comillas y representación de vacíos propios de cada portal.

Un archivo de una fuente soportada se lee con las reglas de esa fuente. Las columnas que esas reglas no conocen se leen como texto, o como número solo si ningún valor cambia. Las reglas del MEF están en el [README](../README.md#qué-corrige-en-los-datos-del-mef).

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

Con un archivo grande, `read` muestra lo mismo que con uno chico. Con `2023-Gasto.csv` (9.1 GB):

```
Listo: 10 741 794 filas y 63 columnas.
Cambios: 9 columnas convertidas a número o fecha, 23 369 586 vacíos a nulo. Detalle: mef.changes(url)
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

**Tiempos con `2023-Gasto.csv`:**

| paso | primera lectura | lecturas siguientes |
|---|---|---|
| consultar al servidor | — | menos de 1 s |
| descargar 9.1 GB | ~14 min | — |
| convertir a Parquet | 3 s | — |
| analizar la tabla (comprobar reglas y contar filas afectadas) | menos de 3 s | — (se guarda con la copia) |
| cargar la tabla completa en pandas | 8 s | 8 s, o menos con `columns=` o `filters=` |

Con un archivo chico como `2026-Gasto-FONDES.csv` (962 KB), todo toma menos de un segundo. La comparación con leer el CSV directo con pandas está en [BENCHMARKS.md](../BENCHMARKS.md).

**Dónde se guarda.** En la carpeta de caché del sistema: `~/Library/Caches/perudatos` en macOS, `~/.cache/perudatos` en Linux y `%LOCALAPPDATA%\perudatos\Cache` en Windows. La variable de entorno `PERUDATOS_CACHE` cambia la ubicación. Cada link tiene su propia copia. Para liberar espacio o forzar una descarga nueva, borra la carpeta.
