"""Orquestador del benchmark.

Uso:
  uv run python correr.py ARCHIVO.csv [ARCHIVO.csv ...] [--repeticiones 3]
                          [--motores pandas,polars,...] [--escenarios A,B,C,D]
                          [--limite-gb 20] [--timeout-s 1800]

Cada medición corre en un proceso nuevo. La memoria máxima se mide muestreando
cada 50 ms el RSS de todo el árbol de procesos (incluye la JVM de Spark). Si una
corrida pasa el límite de memoria o de tiempo, se detiene y se registra así.
Resultados en resultados/: un JSON por corrida completa y resumen.md.
"""

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import psutil

import motores

AQUI = Path(__file__).parent
RESULTADOS = AQUI / "resultados"
TMP = AQUI / ".tmp"


def maquina():
    import duckdb
    import pandas
    import polars
    import pyarrow
    import pyspark

    try:
        cpu = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            check=False,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except OSError:
        cpu = platform.processor()
    return {
        "cpu": cpu or platform.processor(),
        "nucleos": psutil.cpu_count(),
        "ram_gb": round(psutil.virtual_memory().total / 1024**3, 1),
        "sistema": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "versiones": {
            "pandas": pandas.__version__,
            "pyarrow": pyarrow.__version__,
            "polars": polars.__version__,
            "duckdb": duckdb.__version__,
            "pyspark": pyspark.__version__,
            "java": subprocess.run(
                ["java", "-version"], check=False, capture_output=True, text=True
            ).stderr.splitlines()[0]
            if _java()
            else None,
        },
    }


def _java():
    try:
        subprocess.run(["java", "-version"], capture_output=True, check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def medir(motor, escenario, ruta, salida, limite_bytes, timeout_s):
    cmd = [
        sys.executable,
        str(AQUI / "ejecutar_uno.py"),
        motor,
        escenario,
        str(ruta),
        str(salida),
    ]
    proc = subprocess.Popen(
        cmd, cwd=AQUI, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    raiz = psutil.Process(proc.pid)
    pico, inicio, corte = 0, time.perf_counter(), None
    while proc.poll() is None:
        try:
            arbol = [raiz, *raiz.children(recursive=True)]
            rss = sum(p.memory_info().rss for p in arbol if p.is_running())
        except psutil.Error:
            rss = 0
        pico = max(pico, rss)
        if rss > limite_bytes:
            corte = "sin memoria (límite)"
        elif time.perf_counter() - inicio > timeout_s:
            corte = "tiempo agotado"
        if corte:
            for p in reversed(raiz.children(recursive=True)):
                p.kill()
            proc.kill()
            break
        time.sleep(0.05)
    salida_std, error_std = proc.communicate()
    total = time.perf_counter() - inicio
    if corte:
        return {
            "error": corte,
            "pico_mb": round(pico / 1024**2),
            "total_s": round(total, 2),
        }
    try:
        r = json.loads(salida_std.strip().splitlines()[-1])
    except (ValueError, IndexError):
        r = {
            "error": f"falló el proceso: {error_std.strip().splitlines()[-1][:300] if error_std.strip() else proc.returncode}"
        }
    r["pico_mb"] = round(pico / 1024**2)
    r["total_s"] = round(total, 2)
    return r


def parquet_comun(ruta):
    """Parquet de referencia para el escenario D, igual para todos los motores."""
    destino = TMP / f"{Path(ruta).stem}.parquet"
    if not destino.exists():
        motores.duckdb("C", str(ruta), str(destino))
    return destino


def main():
    p = argparse.ArgumentParser()
    p.add_argument("archivos", nargs="+")
    p.add_argument("--repeticiones", type=int, default=3)
    p.add_argument("--motores", default=",".join(motores.MOTORES))
    p.add_argument("--escenarios", default="A,B,C,D")
    p.add_argument("--limite-gb", type=float, default=20)
    p.add_argument("--timeout-s", type=int, default=1800)
    a = p.parse_args()

    TMP.mkdir(exist_ok=True)
    RESULTADOS.mkdir(exist_ok=True)
    info = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "maquina": maquina(),
        "corridas": [],
    }
    print(json.dumps(info["maquina"], ensure_ascii=False, indent=1))

    for archivo in a.archivos:
        ruta = Path(archivo).resolve()
        for escenario in a.escenarios.split(","):
            entrada = parquet_comun(ruta) if escenario == "D" else ruta
            for motor in a.motores.split(","):
                medidas = []
                for rep in range(a.repeticiones):
                    salida = TMP / f"{motor}-{ruta.stem}.parquet"
                    r = medir(
                        motor,
                        escenario,
                        entrada,
                        salida,
                        a.limite_gb * 1024**3,
                        a.timeout_s,
                    )
                    motores.limpiar(str(salida))
                    medidas.append(r)
                    print(
                        f"{ruta.name} {escenario} {motor} #{rep + 1}: {r.get('segundos', '-')} s, {r['pico_mb']} MB {r.get('error') or ''}",
                        flush=True,
                    )
                    if r.get("error") in ("sin memoria (límite)", "tiempo agotado"):
                        break  # no repetir una corrida que no termina
                info["corridas"].append(
                    {
                        "archivo": ruta.name,
                        "bytes": ruta.stat().st_size,
                        "escenario": escenario,
                        "motor": motor,
                        "medidas": medidas,
                    }
                )
                _guardar(info)
    _guardar(info)
    print(f"\nResultados en {RESULTADOS}")


def _guardar(info):
    nombre = info["fecha"].replace(":", "-")
    (RESULTADOS / f"{nombre}.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (RESULTADOS / "resumen.md").write_text(resumen(info), encoding="utf-8")


def resumen(info):
    m = info["maquina"]
    lineas = [
        "# Resultados del benchmark",
        "",
        f"Fecha: {info['fecha']}. Máquina: {m['cpu']}, {m['nucleos']} núcleos, {m['ram_gb']} GB RAM, {m['sistema']}, Python {m['python']}.",
        "Versiones: "
        + ", ".join(f"{k} {v}" for k, v in m["versiones"].items() if v)
        + ".",
        "",
        "## Archivos",
        "",
        "| archivo | tamaño | filas | columnas |",
        "|---|---|---|---|",
        *_archivos(info),
        "",
        "## Mediciones",
        "",
        "Mediana de las repeticiones. Tiempo = solo la operación; arranque = importar el motor y crear la sesión.",
        "",
        "| archivo | tamaño | escenario | motor | tiempo (s) | arranque (s) | memoria máx. (MB) | resultado |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in info["corridas"]:
        ok = [x for x in c["medidas"] if not x.get("error")]
        if ok:
            t = statistics.median(x["segundos"] for x in ok)
            arr = statistics.median(x["arranque_s"] for x in ok)
            mem = statistics.median(x["pico_mb"] for x in ok)
            met = ok[0]["metricas"]
            res = ", ".join(f"{k}={v}" for k, v in met.items())
            lineas.append(
                f"| {c['archivo']} | {_tamano(c['bytes'])} | {c['escenario']} | {c['motor']} | {t:.2f} | {arr:.2f} | {mem:.0f} | {res} |"
            )
        else:
            x = c["medidas"][0]
            lineas.append(
                f"| {c['archivo']} | {_tamano(c['bytes'])} | {c['escenario']} | {c['motor']} | - | - | {x['pico_mb']} | {x['error']} |"
            )
    return "\n".join(lineas) + "\n"


def _archivos(info):
    """Una fila por archivo: tamaño en disco y filas y columnas leídas con esquema (escenario B)."""
    vistos = {}
    for c in info["corridas"]:
        fila = vistos.setdefault(c["archivo"], {"bytes": c["bytes"], "filas": "-", "columnas": "-"})
        ok = [x for x in c["medidas"] if not x.get("error")]
        if c["escenario"] == "B" and ok and fila["filas"] == "-":
            fila["filas"] = f"{ok[0]['metricas']['filas']:,}".replace(",", " ")
            fila["columnas"] = ok[0]["metricas"]["columnas"]
    return [
        f"| {nombre} | {_tamano(f['bytes'])} | {f['filas']} | {f['columnas']} |"
        for nombre, f in vistos.items()
    ]


def _tamano(n):
    for unidad, base in (("GB", 1024**3), ("MB", 1024**2), ("KB", 1024)):
        if n >= base:
            return f"{n / base:.1f} {unidad}"
    return f"{n} B"


if __name__ == "__main__":
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    main()
