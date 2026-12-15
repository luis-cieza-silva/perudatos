"""Gráficos del README: ventajas de perudatos frente a leer el CSV directo con pandas.

Uso: uv run python graficos.py [resultados/<corrida>.json]

Escribe tres SVG en ../assets/. Los datos de lectura salen del JSON del benchmark;
los de descarga y caché se midieron aparte con 2026-Gasto-Diario.csv y están abajo.
"""

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt

AQUI = Path(__file__).parent
SALIDA = AQUI.parent / "assets"
ARCHIVO = "2026-Gasto-Diario.csv"

# Medido aparte con 2026-Gasto-Diario.csv (9.4 GB) el 2026-12-15; mediana de 3 salvo la
# descarga y la conversión, medidas una vez.
DESCARGA_S = 506  # descarga completa desde el servidor del MEF, ~19 MB/s
CONVERSION_S = 3  # CSV a Parquet crudo con perudatos (core.cache.csv_to_parquet): 2.6 s
ANALISIS_S = 1  # pasada de reglas sobre la tabla, solo la primera vez: 0.6 s
LECTURA_S = 4  # Parquet a DataFrame de pandas con las reglas aplicadas: 3.8 s
CONSULTA_S = 1  # petición condicional al servidor (ETag), cota superior: 0.25 s
PARQUET_BYTES = 349_891_471  # copia en caché que deja perudatos
LECTURAS = 5

PANDAS = "#9aa0a6"
PERUDATOS = "#c8102e"
TEXTO = "#202124"

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.size": 12,
        "axes.edgecolor": "#dadce0",
        "axes.labelcolor": TEXTO,
        "xtick.color": TEXTO,
        "ytick.color": TEXTO,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "svg.fonttype": "none",
    }
)


def datos(ruta):
    info = json.loads(ruta.read_text(encoding="utf-8"))
    corridas = [c for c in info["corridas"] if c["archivo"] == ARCHIVO]

    def metrica(escenario, motor, clave):
        for c in corridas:
            if c["escenario"] == escenario and c["motor"] == motor:
                ok = [x for x in c["medidas"] if not x.get("error")]
                return sorted(x[clave] if clave in x else x["metricas"][clave] for x in ok)[
                    len(ok) // 2
                ]
        raise KeyError((escenario, motor, clave))

    return {
        "csv_bytes": corridas[0]["bytes"],
        "pandas_lectura_s": metrica("A", "pandas", "segundos"),
        "ceros_pandas": metrica("A", "pandas", "codigo_con_ceros"),
        "ceros_total": metrica("B", "polars", "codigo_con_ceros"),
    }


def tiempo(d):
    lecturas = range(1, LECTURAS + 1)
    por_lectura_pandas = (DESCARGA_S + d["pandas_lectura_s"]) / 60
    pandas = [por_lectura_pandas * n for n in lecturas]
    primera = (DESCARGA_S + CONVERSION_S + ANALISIS_S + LECTURA_S) / 60
    siguiente = (CONSULTA_S + LECTURA_S) / 60
    perudatos = [primera + siguiente * (n - 1) for n in lecturas]

    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(lecturas, pandas, "o-", color=PANDAS, lw=2.5, ms=7, label="pd.read_csv(url)")
    ax.plot(lecturas, perudatos, "o-", color=PERUDATOS, lw=2.5, ms=7, label="mef.read(url)")
    ax.annotate(
        f"{pandas[-1]:.0f} min",
        (lecturas[-1], pandas[-1]),
        xytext=(8, 0),
        textcoords="offset points",
        va="center",
        color=PANDAS,
        fontweight="bold",
    )
    ax.annotate(
        f"{perudatos[-1]:.0f} min",
        (lecturas[-1], perudatos[-1]),
        xytext=(8, 0),
        textcoords="offset points",
        va="center",
        color=PERUDATOS,
        fontweight="bold",
    )
    ax.set_xticks(list(lecturas))
    ax.set_xlim(0.7, LECTURAS + 0.8)
    ax.set_ylim(0, pandas[-1] * 1.12)
    ax.set_xlabel("lectura del mismo archivo")
    ax.set_ylabel("minutos acumulados")
    ax.set_title(
        f"Tiempo acumulado: leer {ARCHIVO} ({d['csv_bytes'] / 1024**3:.1f} GB) varias veces",
        loc="left",
        fontsize=13,
        fontweight="bold",
        color=TEXTO,
    )
    ax.legend(frameon=False, loc="upper left")
    ax.grid(axis="y", color="#f1f3f4")
    nota = (
        f"pandas descarga el archivo en cada lectura (~{DESCARGA_S / 60:.0f} min). "
        "perudatos lo descarga "
        "una vez;\nlas siguientes lecturas consultan al servidor si cambió y leen la copia "
        f"local ({CONSULTA_S + LECTURA_S} s)."
    )
    fig.text(0.01, -0.02, nota, fontsize=9.5, color="#5f6368", va="top")
    guardar(fig, "tiempo.svg")


def barras(nombre, titulo, etiquetas, valores, textos, nota):
    fig, ax = plt.subplots(figsize=(6, 2.6))
    y = [1, 0]
    ax.barh(y, valores, color=[PANDAS, PERUDATOS], height=0.55)
    ax.set_yticks(y, etiquetas)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    tope = max(valores)
    for yi, v, t, c in zip(y, valores, textos, [PANDAS, PERUDATOS], strict=True):
        ax.text(v + tope * 0.02, yi, t, va="center", color=c, fontweight="bold")
    ax.set_xlim(0, tope * 1.3)
    ax.set_title(titulo, loc="left", fontsize=13, fontweight="bold", color=TEXTO)
    fig.text(0.01, -0.02, nota, fontsize=9.5, color="#5f6368", va="top")
    guardar(fig, nombre)


def guardar(fig, nombre):
    SALIDA.mkdir(exist_ok=True)
    fig.savefig(SALIDA / nombre, bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)
    print(SALIDA / nombre)


def main():
    if len(sys.argv) > 1:
        ruta = Path(sys.argv[1])
    else:
        ruta = max((AQUI / "resultados").glob("*.json"))
    d = datos(ruta)

    tiempo(d)
    barras(
        "disco.svg",
        "Espacio en disco",
        ["CSV descargado a mano", "copia de perudatos"],
        [d["csv_bytes"] / 1024**3, PARQUET_BYTES / 1024**3],
        [f"{d['csv_bytes'] / 1024**3:.1f} GB", f"{PARQUET_BYTES / 1024**2:.0f} MB"],
        "perudatos guarda el archivo en Parquet y borra el CSV.",
    )
    pct = 100 * d["ceros_pandas"] / d["ceros_total"]
    barras(
        "codigos.svg",
        "Códigos de PLIEGO con sus ceros a la izquierda",
        ["pd.read_csv", "mef.read"],
        [pct, 100],
        [f"{pct:.1f} %" if pct >= 0.1 else f"{pct:.3f} %", "100 %"],
        f"pandas por defecto conserva {d['ceros_pandas']:,} de {d['ceros_total']:,}.".replace(
            ",", " "
        ),
    )


if __name__ == "__main__":
    main()
