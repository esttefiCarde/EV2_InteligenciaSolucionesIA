"""Gráficos estáticos de observabilidad para el informe (PNG en docs/observabilidad/).

Uso:
    python scripts/graficos_observabilidad.py                       # usa las corridas *_real si existen
    python scripts/graficos_observabilidad.py --modo simulado       # o las corridas simuladas

Necesita las corridas de scripts/observar_agente.py: antes_<modo>, despues_<modo>, antes_<modo>_falla_llm,
despues_<modo>_falla_llm y (opcional) despues_<modo>_falla_rag20.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import OBS_DIR  # noqa: E402
from src.observabilidad import leer  # noqa: E402

ANTES, DESPUES = "#f47230", "#257de0"     # paleta categórica validada: slot 2 = antes, slot 1 = después
TINTA, TINTA_2, GRILLA = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": TINTA_2,
                     "axes.labelcolor": TINTA, "xtick.color": TINTA_2, "ytick.color": TINTA_2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRILLA, "grid.linewidth": .8, "axes.axisbelow": True})


def resumen(etiqueta):
    p = OBS_DIR / etiqueta / "resumen.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def barras_pareadas(ax, categorias, va, vb, formato, etiquetas=("Antes (EP2)", "Después (EP3)")):
    y = range(len(categorias))
    alto = .36
    ax.barh([i + alto / 2 + .02 for i in y], va, height=alto, color=ANTES, label=etiquetas[0])
    ax.barh([i - alto / 2 - .02 for i in y], vb, height=alto, color=DESPUES, label=etiquetas[1])
    for i, (a, b) in enumerate(zip(va, vb)):
        ax.text(a, i + alto / 2 + .02, " " + formato(a), va="center", fontsize=8.5, color=TINTA)
        ax.text(b, i - alto / 2 - .02, " " + formato(b), va="center", fontsize=8.5, color=TINTA)
    ax.set_yticks(list(y), categorias)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)


def guardar(fig, nombre, destino):
    fig.tight_layout()
    fig.savefig(destino / nombre, dpi=160, facecolor="white")
    plt.close(fig)
    print("  ·", (destino / nombre).relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", default=None, help="real o simulado (por defecto, real si existe)")
    modo = ap.parse_args().modo or ("real" if (OBS_DIR / "despues_real").exists() else "simulado")
    destino = ROOT / "docs" / "observabilidad"
    destino.mkdir(parents=True, exist_ok=True)
    ra, rd = resumen(f"antes_{modo}"), resumen(f"despues_{modo}")
    if not (ra and rd):
        sys.exit(f"Faltan las corridas antes_{modo} y despues_{modo}: ejecuta scripts/observar_agente.py")
    print(f"Gráficos ({modo}) en {destino.relative_to(ROOT)}:")

    # 1) Indicadores de calidad antes / después
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    nombres = ["Precisión", "Consistencia", "Determinismo\n(repeticiones)"]
    va = [ra["precision"]["global"], ra["consistencia"]["global"], ra["consistencia"]["determinismo_entre_repeticiones"]]
    vb = [rd["precision"]["global"], rd["consistencia"]["global"], rd["consistencia"]["determinismo_entre_repeticiones"]]
    barras_pareadas(ax, nombres, va, vb, lambda v: f"{v:.1%}")
    ax.set_xlim(0, 1.12)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title(f"Calidad de las decisiones del agente · {rd['conversaciones']} conversaciones por corrida",
                 loc="left", fontsize=11, color=TINTA)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.16), ncol=2, frameon=False)
    guardar(fig, "01_calidad_antes_despues.png", destino)

    # 2) Precisión por tipo de variación de los datos
    tipos = sorted(rd["precision"]["por_tipo_variacion"], key=lambda t: rd["precision"]["por_tipo_variacion"][t])
    fig, ax = plt.subplots(figsize=(7.2, 4.3))
    barras_pareadas(ax, tipos, [ra["precision"]["por_tipo_variacion"].get(t, 0) for t in tipos],
                    [rd["precision"]["por_tipo_variacion"][t] for t in tipos], lambda v: f"{v:.0%}")
    ax.set_xlim(0, 1.15)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title("Precisión según cómo escribe el estudiante", loc="left", fontsize=11, color=TINTA)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.16), ncol=2, frameon=False)
    guardar(fig, "02_precision_por_variacion.png", destino)

    # 3) LLM caído: latencia por turno y errores acumulados
    fa, fd = OBS_DIR / f"antes_{modo}_falla_llm", OBS_DIR / f"despues_{modo}_falla_llm"
    if fa.exists() and fd.exists():
        ta, td = leer(fa / "turnos.jsonl"), leer(fd / "turnos.jsonl")
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 3.4))
        for i, (turnos, color, nombre) in enumerate(((ta, ANTES, "Antes"), (td, DESPUES, "Después"))):
            lat = [t["latencia_ms"] for t in turnos]
            ax1.scatter(lat, [i + (j % 7 - 3) * .04 for j in range(len(lat))], s=14, color=color, alpha=.6,
                        edgecolors="white", linewidths=.5)
            p95 = sorted(lat)[int(.95 * (len(lat) - 1))]
            ax1.text(max(lat) * 1.3, i, f"p95 {p95:.0f} ms", va="center", fontsize=8.5, color=TINTA)
        ax1.set_xscale("log")
        ax1.set_yticks([0, 1], ["Antes (EP2)", "Después (EP3)"])
        ax1.set_ylim(-.6, 1.6)
        ax1.set_xlim(right=max(t["latencia_ms"] for t in ta + td) * 8)
        ax1.set_xlabel("Latencia por turno (ms, escala log)")
        ax1.grid(axis="y", visible=False)
        ax1.set_title("Con el LLM caído", loc="left", fontsize=11, color=TINTA)
        for turnos, color, nombre in ((ta, ANTES, "Antes (EP2)"), (td, DESPUES, "Después (EP3)")):
            acum, total = [], 0
            for t in turnos:
                total += t.get("llm_errores", 0)
                acum.append(total)
            ax2.step(range(len(acum)), acum, where="post", color=color, linewidth=2, label=nombre)
            ax2.text(len(acum) - 1, acum[-1], f" {acum[-1]}", va="center", fontsize=8.5, color=TINTA)
        ax2.set_xlabel("Turno")
        ax2.set_ylabel("Errores del LLM acumulados")
        ax2.set_title("Llamadas a un proveedor caído", loc="left", fontsize=11, color=TINTA)
        ax2.legend(frameon=False, loc="upper left")
        guardar(fig, "03_llm_caido_latencia_errores.png", destino)

    # 4) Reparto del tiempo por fase (sin fallas inyectadas)
    fases = rd["latencia_ms"]["por_fase_pct"]
    orden = sorted(fases, key=fases.get)
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    ax.barh(orden, [fases[f] for f in orden], height=.55, color=DESPUES)
    for i, f in enumerate(orden):
        ax.text(fases[f], i, f" {fases[f]:.1f} %", va="center", fontsize=8.5, color=TINTA)
    ax.set_xlim(0, max(fases.values()) * 1.2)
    ax.set_xlabel("% del tiempo total de los turnos")
    ax.grid(axis="y", visible=False)
    ax.set_title(f"Dónde se va el tiempo de un turno (después, modo {modo})", loc="left", fontsize=11, color=TINTA)
    guardar(fig, "04_tiempo_por_fase.png", destino)

    # 5) Resiliencia ante fallas de la búsqueda documental
    rr = resumen(f"despues_{modo}_falla_rag20")
    if rr:
        fig, ax = plt.subplots(figsize=(7.2, 2.6))
        nombres = ["Llamadas a herramientas\ncon error", "Turnos con error", "Precisión final"]
        valores = [rr["errores"]["tasa_error_herramientas"], rr["errores"]["tasa_turnos_con_error"],
                   rr["precision"]["global"]]
        ax.barh(nombres, valores, height=.5, color=DESPUES)
        for i, v in enumerate(valores):
            ax.text(v, i, f" {v:.1%}", va="center", fontsize=8.5, color=TINTA)
        ax.set_xlim(0, 1.12)
        ax.invert_yaxis()
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.grid(axis="y", visible=False)
        ax.set_title("Con 20 % de fallas inyectadas en la búsqueda documental", loc="left", fontsize=11, color=TINTA)
        guardar(fig, "05_resiliencia_falla_rag.png", destino)


if __name__ == "__main__":
    main()
