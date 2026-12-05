"""Análisis de registros de ejecución del agente (EP3): detecta anomalías, errores y cuellos de botella.

Uso:
    python scripts/analizar_logs.py --corrida despues_real          # una corrida de observar_agente.py
    python scripts/analizar_logs.py                                  # uso real de la app (logs/observabilidad.jsonl)
    python scripts/analizar_logs.py --consola salida.txt             # además cuenta los [WARN] de una consola
    python scripts/analizar_logs.py --comparar antes_real despues_real   # tabla antes / después

Genera un reporte en evidencia/ (Markdown y JSON). Las reglas de detección son explícitas para que cada
hallazgo se pueda verificar en el log: el reporte cita el turno, la fase y la herramienta involucrados.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import OBS_DIR, OBS_LOG_PATH  # noqa: E402
from src.analisis_logs import a_markdown, analizar  # noqa: E402
from src.observabilidad import leer  # noqa: E402

EVIDENCIA = ROOT / "evidencia"


def comparar(a: str, b: str) -> str:
    ra = json.loads((OBS_DIR / a / "resumen.json").read_text(encoding="utf-8"))
    rb = json.loads((OBS_DIR / b / "resumen.json").read_text(encoding="utf-8"))
    filas = [("Precisión", "precision", "global", True), ("Consistencia", "consistencia", "global", True),
             ("Turnos con error", "errores", "tasa_turnos_con_error", True),
             ("Errores de herramientas", "errores", "tasa_error_herramientas", True),
             ("Errores del LLM", "errores", "llm_errores", False),
             ("Falsos positivos del guardrail", "errores", "falsos_positivos_guardrail", False)]
    lineas = [f"# Comparación {a} → {b}", "", f"| Métrica | {a} | {b} |", "|---|---|---|"]
    for nombre, grupo, clave, es_pct in filas:
        va, vb = ra[grupo].get(clave), rb[grupo].get(clave)
        f = (lambda v: f"{v:.1%}" if v is not None else "—") if es_pct else (lambda v: str(v))
        lineas.append(f"| {nombre} | {f(va)} | {f(vb)} |")
    for k in ("p50", "p95", "max"):
        lineas.append(f"| Latencia por turno {k} (ms) | {ra['latencia_ms']['turno'][k]} | {rb['latencia_ms']['turno'][k]} |")
    lineas.append(f"| Duración total (s) | {ra['duracion_total_s']} | {rb['duracion_total_s']} |")
    lineas.append(f"| CPU por turno, media (ms) | {ra['recursos']['cpu_ms_turno'].get('media')} | "
                  f"{rb['recursos']['cpu_ms_turno'].get('media')} |")
    return "\n".join(lineas) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corrida", help="carpeta en evaluacion/observabilidad/")
    ap.add_argument("--log", default=str(OBS_LOG_PATH), help="log JSONL a analizar si no se indica --corrida")
    ap.add_argument("--consola", help="archivo de texto con la salida de la consola (cuenta los [WARN])")
    ap.add_argument("--comparar", nargs=2, metavar=("ANTES", "DESPUES"))
    a = ap.parse_args()
    EVIDENCIA.mkdir(exist_ok=True)
    if a.comparar:
        md = comparar(*a.comparar)
        destino = EVIDENCIA / f"comparacion_{a.comparar[0]}_vs_{a.comparar[1]}.md"
        destino.write_text(md, encoding="utf-8")
        print(md)
        print(f"Guardado en {destino.relative_to(ROOT)}")
        return
    if a.corrida:
        turnos = leer(OBS_DIR / a.corrida / "turnos.jsonl")
        corridas = leer(OBS_DIR / a.corrida / "corridas.jsonl")
        nombre = a.corrida
    else:
        turnos, corridas, nombre = leer(Path(a.log)), [], "uso_real"
    consola = Path(a.consola).read_text(encoding="utf-8", errors="ignore") if a.consola else ""
    if not turnos:
        print("No hay turnos registrados. Ejecuta primero scripts/observar_agente.py o usa la app.")
        return
    res = analizar(turnos, corridas, consola)
    (EVIDENCIA / f"analisis_logs_{nombre}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2),
                                                           encoding="utf-8")
    (EVIDENCIA / f"analisis_logs_{nombre}.md").write_text(a_markdown(nombre, res), encoding="utf-8")
    print(f"=== Análisis de registros · {nombre} ({len(turnos)} turnos) ===")
    for h in res["hallazgos"]:
        print(f"[{h['severidad']:>5}] {h['id']} {h['tipo']}: {h['titulo']}")
    print(f"Reporte: evidencia/analisis_logs_{nombre}.md")


if __name__ == "__main__":
    main()
