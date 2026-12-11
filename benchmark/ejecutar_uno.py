"""Ejecuta un motor en un escenario sobre un archivo e imprime el resultado en JSON.

Uso interno de correr.py: cada medición corre en un proceso nuevo para que la
memoria máxima de una corrida no contamine a la siguiente.
"""

import json
import sys
import time

inicio = time.perf_counter()
motor, escenario, ruta, salida = sys.argv[1:5]

import motores

funcion = motores.MOTORES[motor]
extra = {}
if motor == "pyspark":
    extra["spark"] = motores._spark()
elif motor in ("pandas", "pandas-pyarrow"):
    import pandas  # noqa: F401
    import pyarrow.parquet  # noqa: F401  (to_parquet y read_parquet lo cargan tarde)
else:
    __import__(motor)
arranque = time.perf_counter() - inicio

t0 = time.perf_counter()
try:
    metricas = funcion(escenario, ruta, salida, **extra)
    error = None
except Exception as e:  # noqa: BLE001 (el error de lectura también es un resultado)
    metricas, error = {}, f"{type(e).__name__}: {str(e).splitlines()[0][:300]}"
segundos = time.perf_counter() - t0

print(
    json.dumps(
        {
            "arranque_s": round(arranque, 3),
            "segundos": round(segundos, 3),
            "metricas": metricas,
            "error": error,
        }
    )
)
