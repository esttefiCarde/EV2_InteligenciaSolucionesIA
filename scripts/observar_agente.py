"""Observabilidad del agente (EP3): ejecuta los escenarios con variabilidad de datos y mide el agente.

Uso (desde la carpeta del proyecto, con el entorno virtual activado):
    python scripts/observar_agente.py                       # agente actual con el índice real (ChromaDB)
    python scripts/observar_agente.py --antes               # mismo agente con el comportamiento de la EP2
    python scripts/observar_agente.py --simulado            # RAG simulado: sin red ni modelos (reproducible)
    python scripts/observar_agente.py --falla-llm           # inyecta un LLM caído (como GitHub Models retirado)
    python scripts/observar_agente.py --falla-rag 0.2       # 20 % de fallas aleatorias en la búsqueda documental

Cada combinación caso × variante × repetición usa un estudiante nuevo y una memoria temporal.
Resultados en evaluacion/observabilidad/<etiqueta>/:
    turnos.jsonl     un evento por turno (latencia por fase y herramienta, CPU, memoria, errores, LLM)
    corridas.jsonl   una línea por conversación: resultado esperado vs. obtenido y firma de la decisión
    resumen.json     métricas agregadas: precisión, consistencia, errores, latencia y recursos
"""
import argparse
import json
import os
import random
import re
import shutil
import statistics
import sys
import tempfile
import time
import tracemalloc
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Patrones para verificar que ningún dato personal llegó al log (se revisan los eventos escritos)
PII = (re.compile(r"\d{1,2}\.\d{3}\.\d{3}-?[\dkK]"), re.compile(r"\b\d{7,8}-[\dkK]\b"),
       re.compile(r"\b9\d{8}\b"), re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"))


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulado", action="store_true", help="RAG simulado y sin LLM (no requiere el índice)")
    ap.add_argument("--antes", action="store_true", help="desactiva las correcciones de la EP3 (línea base)")
    ap.add_argument("--etiqueta", help="nombre de la corrida (por defecto: antes / despues + modo)")
    ap.add_argument("--reps", type=int, default=3, help="repeticiones de cada variante (consistencia)")
    ap.add_argument("--casos", nargs="*", help="solo estos casos, p. ej. V01 V04")
    ap.add_argument("--falla-llm", action="store_true", help="inyecta un planificador LLM que falla como GitHub Models")
    ap.add_argument("--demora-llm-ms", type=int, default=400, help="demora de cada llamada fallida al LLM inyectado")
    ap.add_argument("--falla-rag", type=float, default=0.0, help="probabilidad de falla de la búsqueda documental")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--escenarios", default=str(ROOT / "evaluacion" / "escenarios_variabilidad.json"))
    return ap.parse_args()


class RagInestable:
    """Envuelve el RAG e inyecta fallas aleatorias (con semilla) para medir la frecuencia de errores y el
    comportamiento de reintento del Manager ante una herramienta poco confiable."""

    def __init__(self, rag, prob: float, semilla: int):
        self.rag, self.prob, self.azar = rag, prob, random.Random(semilla)

    def __call__(self, *a, **k):
        if self.prob and self.azar.random() < self.prob:
            raise TimeoutError("búsqueda documental no disponible (falla inyectada)")
        return self.rag(*a, **k)

    def __getattr__(self, nombre):
        return getattr(self.rag, nombre)


def planificador_caido(demora_ms: int):
    """Imita al proveedor retirado: cada llamada tarda y termina en el mismo error que GitHub Models."""
    from src.llm import CONTADOR

    def planificar_llm(consulta, contexto):
        CONTADOR.llamadas += 1
        time.sleep(demora_ms / 1000)
        CONTADOR.errores += 1
        raise ValueError("Unexpected response type from OpenAI-compatible endpoint. Expected a dict or "
                         "openai.BaseModel, got str: 'OK\\r\\n'")
    return planificar_llm


def crear(args, salidas: Path, log_obs: Path):
    if args.simulado:
        from src.agente import AgenteDuoc
        from src.memoria import MemoriaAgente
        from tests.simulados import RagSimulado
        agente = AgenteDuoc(rag=RagSimulado(), memoria=MemoriaAgente(":memory:"), salidas=salidas,
                            registrar=False, log_obs=log_obs)
    else:
        from src.agente import crear_agente
        agente = crear_agente(memoria_db=":memory:", dir_vectorial=None, salidas=salidas, registrar=False,
                              log_obs=log_obs)
    if args.falla_rag:
        agente.rag = RagInestable(agente.rag, args.falla_rag, args.semilla)
    if args.falla_llm:
        agente.planificador_llm = planificador_caido(args.demora_llm_ms)
    return agente


# ---------------------------------------------------------------- verificación
def verificar(esperado: dict, respuestas: list, agente, usuario: str, eventos: list) -> dict:
    """Compara el último turno (y la memoria resultante) con lo esperado. Devuelve {criterio: bool}."""
    r = respuestas[-1]
    tramites = agente.memoria.tramites(usuario)
    etapas = {t["etapa"] for t in tramites}
    ok = {}
    for k, v in esperado.items():
        if k == "intencion":
            ok[k] = r.intencion == v
        elif k == "estrategia":
            ok[k] = r.estrategia == v
        elif k == "herramientas_incluye":
            ok[k] = all(h in r.herramientas for h in v)
        elif k == "herramientas_excluye":
            ok[k] = not any(h in r.herramientas for h in v)
        elif k == "etapa":
            ok[k] = v in etapas
        elif k == "etapa_no":
            ok[k] = v not in etapas
        elif k == "esperando":
            ok[k] = r.esperando == v
        elif k == "derivado":
            ok[k] = r.derivado == v
        elif k == "texto_incluye":
            ok[k] = all(t.lower() in r.texto.lower() for t in v)
        elif k == "datos_sensibles":
            ok[k] = any(x.datos_sensibles for x in respuestas) == v
        elif k == "sin_pii_en_log":
            ok[k] = not any(p.search(e.get("consulta", "")) for e in eventos for p in PII) == v
        elif k == "bloqueado":
            ok[k] = (r.estrategia == "bloqueada") == v
        elif k == "perfil_carrera":
            ok[k] = agente.memoria.perfil(usuario).get("carrera") == v
        elif k == "sin_herramienta_en_ultimo_turno":
            ok[k] = v not in r.herramientas
        elif k == "memoria_vacia":
            ok[k] = (not agente.memoria.perfil(usuario) and not tramites) == v
    return ok


def firma(r, agente, usuario: str) -> str:
    """Resumen de la decisión del agente: dos ejecuciones son consistentes si tienen la misma firma."""
    tramites = agente.memoria.tramites(usuario)
    return json.dumps({"intencion": r.intencion, "estrategia": r.estrategia,
                       "herramientas": sorted(set(r.herramientas)), "derivado": r.derivado,
                       "esperando": r.esperando, "etapa": tramites[0]["etapa"] if tramites else None},
                      ensure_ascii=False, sort_keys=True)


# ------------------------------------------------------------------ métricas
def pct(valores: list, p: float):
    if not valores:
        return None
    v = sorted(valores)
    k = (len(v) - 1) * p / 100
    f, c = int(k), min(int(k) + 1, len(v) - 1)
    return round(v[f] + (v[c] - v[f]) * (k - f), 2)


def estadisticas(valores: list) -> dict:
    valores = [x for x in valores if x is not None]
    if not valores:
        return {"n": 0}
    return {"n": len(valores), "media": round(statistics.mean(valores), 2), "p50": pct(valores, 50),
            "p95": pct(valores, 95), "max": round(max(valores), 2), "min": round(min(valores), 2)}


def resumir(corridas: list, turnos: list, meta: dict) -> dict:
    # Precisión: conversaciones cuyo último turno cumple todo lo esperado
    por_caso, por_tipo, por_criterio = defaultdict(list), defaultdict(list), defaultdict(list)
    for c in corridas:
        por_caso[c["caso"]].append(c["correcto"])
        por_tipo[c["tipo"]].append(c["correcto"])
        for k, v in c["criterios"].items():
            por_criterio[k].append(v)
    tasa = lambda xs: round(sum(xs) / len(xs), 4) if xs else None  # noqa: E731

    # Consistencia: entre variantes y repeticiones de un caso (firma modal) y entre repeticiones (determinismo)
    firmas_caso, firmas_variante = defaultdict(list), defaultdict(list)
    for c in corridas:
        firmas_caso[c["caso"]].append(c["firma"])
        firmas_variante[(c["caso"], c["variante"])].append(c["firma"])
    consistencia_caso = {k: round(Counter(v).most_common(1)[0][1] / len(v), 4) for k, v in firmas_caso.items()}
    determinismo = [Counter(v).most_common(1)[0][1] / len(v) for v in firmas_variante.values()]

    # Errores
    llamadas_herr = [h for t in turnos for h in t.get("herramientas", [])]
    errores = Counter(e["origen"].split(":")[0] for t in turnos for e in t.get("errores", []))
    excepciones = sum(1 for c in corridas if c.get("excepcion"))
    fp_guardrail = [c for c in corridas if c["caso"] == "V08" and not c["criterios"].get("bloqueado", True)]

    # Latencia y recursos
    lat = [t["latencia_ms"] for t in turnos]
    por_estrategia = defaultdict(list)
    for t in turnos:
        por_estrategia[t.get("estrategia") or "?"].append(t["latencia_ms"])
    fases = defaultdict(float)
    for t in turnos:
        for f, ms in (t.get("fases_ms") or {}).items():
            fases[f] += ms
    total_fases = sum(fases.values()) or 1
    por_herr = defaultdict(list)
    for h in llamadas_herr:
        por_herr[h["nombre"]].append(h["ms"])

    return {
        **meta,
        "conversaciones": len(corridas), "turnos": len(turnos),
        "precision": {"global": tasa([c["correcto"] for c in corridas]),
                      "por_caso": {k: tasa(v) for k, v in sorted(por_caso.items())},
                      "por_tipo_variacion": {k: tasa(v) for k, v in sorted(por_tipo.items())},
                      "por_criterio": {k: tasa(v) for k, v in sorted(por_criterio.items())}},
        "consistencia": {"global": round(statistics.mean(consistencia_caso.values()), 4) if consistencia_caso else None,
                         "por_caso": dict(sorted(consistencia_caso.items())),
                         "determinismo_entre_repeticiones": round(statistics.mean(determinismo), 4) if determinismo else None},
        "errores": {"turnos_con_error": sum(1 for t in turnos if t.get("errores")),
                    "tasa_turnos_con_error": tasa([bool(t.get("errores")) for t in turnos]),
                    "por_origen": dict(errores),
                    "llamadas_herramientas": len(llamadas_herr),
                    "tasa_error_herramientas": tasa([h["estado"] == "error" for h in llamadas_herr]),
                    "excepciones_no_controladas": excepciones,
                    "llm_errores": sum(t.get("llm_errores", 0) for t in turnos),
                    "llm_fallbacks": sum(t.get("llm_fallbacks", 0) for t in turnos),
                    "falsos_positivos_guardrail": len(fp_guardrail),
                    "turnos_bloqueados": sum(1 for t in turnos if t.get("estrategia") == "bloqueada"),
                    "derivaciones": sum(1 for t in turnos if t.get("derivado"))},
        "latencia_ms": {"turno": estadisticas(lat),
                        "por_estrategia": {k: estadisticas(v) for k, v in sorted(por_estrategia.items())},
                        "por_fase_total_ms": {k: round(v, 2) for k, v in sorted(fases.items(), key=lambda x: -x[1])},
                        "por_fase_pct": {k: round(100 * v / total_fases, 1) for k, v in sorted(fases.items(), key=lambda x: -x[1])},
                        "por_herramienta": {k: estadisticas(v) for k, v in sorted(por_herr.items())}},
        "recursos": {"cpu_ms_turno": estadisticas([t.get("cpu_ms") for t in turnos]),
                     "mem_pico_kb_turno": estadisticas([t.get("mem_pico_kb") for t in turnos]),
                     "llamadas_llm": sum(t.get("llamadas_llm", 0) for t in turnos),
                     "llamadas_llm_por_turno": round(sum(t.get("llamadas_llm", 0) for t in turnos) / len(turnos), 3) if turnos else 0,
                     "herramientas_por_turno": round(len(llamadas_herr) / len(turnos), 3) if turnos else 0},
    }


def main():
    args = parse_args()
    if args.antes:  # antes de importar src: la configuración se lee al importar
        os.environ["CORRECCIONES_EP3"] = "0"
        os.environ["LLM_DISYUNTOR"] = "0"
    modo = "simulado" if args.simulado else "real"
    etiqueta = args.etiqueta or (("antes" if args.antes else "despues") + f"_{modo}"
                                 + ("_falla_llm" if args.falla_llm else "")
                                 + (f"_falla_rag{int(args.falla_rag * 100)}" if args.falla_rag else ""))
    from src.config import CORRECCIONES_EP3, LLM_DISYUNTOR, OBS_DIR
    from src.llm import ESTADO_LLM
    from src.observabilidad import leer

    destino = OBS_DIR / etiqueta
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    log_turnos = destino / "turnos.jsonl"
    escenarios = json.loads(Path(args.escenarios).read_text(encoding="utf-8"))["casos"]
    if args.casos:
        escenarios = [c for c in escenarios if c["id"] in args.casos]

    tracemalloc.start()
    t_inicio = time.perf_counter()
    corridas = []
    with tempfile.TemporaryDirectory() as tmp:
        t_carga = time.perf_counter()
        agente = crear(args, Path(tmp), log_turnos)
        carga_s = round(time.perf_counter() - t_carga, 2)
        for caso in escenarios:
            fecha = date.fromisoformat(caso["fecha"])
            for j, variante in enumerate(caso["variantes"]):
                for rep in range(args.reps):
                    usuario = f"obs-{caso['id']}-{j}-{rep}"
                    n_antes = len(leer(log_turnos))
                    respuestas, excepcion = [], None
                    for k, mensaje in enumerate(variante["mensajes"]):
                        agente.etiquetas = {"corrida": etiqueta, "caso": caso["id"], "variante": j,
                                            "tipo_variacion": variante["tipo"], "rep": rep, "turno": k,
                                            "ultimo_turno": k == len(variante["mensajes"]) - 1}
                        try:
                            respuestas.append(agente.conversar(mensaje, usuario, "s1", fecha))
                        except Exception as e:  # se registra y la corrida continúa
                            excepcion = f"{type(e).__name__}: {str(e)[:200]}"
                            break
                    eventos = leer(log_turnos)[n_antes:]
                    criterios = verificar(caso["esperado"], respuestas, agente, usuario, eventos) if respuestas and not excepcion \
                        else {k: False for k in caso["esperado"]}
                    corridas.append({
                        "corrida": etiqueta, "caso": caso["id"], "nombre": caso["nombre"], "variante": j,
                        "tipo": variante["tipo"], "rep": rep, "mensajes": variante["mensajes"],
                        "correcto": bool(criterios) and all(criterios.values()), "criterios": criterios,
                        "firma": firma(respuestas[-1], agente, usuario) if respuestas and not excepcion else "excepcion",
                        "excepcion": excepcion,
                        "latencia_ms": round(sum(e.get("latencia_ms", 0) for e in eventos), 2),
                        "turnos": len(eventos)})
                    agente.memoria.olvidar(usuario) if hasattr(agente.memoria, "olvidar") else None
    duracion = round(time.perf_counter() - t_inicio, 2)
    pico_proceso_mb = round(tracemalloc.get_traced_memory()[1] / 1024 / 1024, 2)
    tracemalloc.stop()

    turnos = leer(log_turnos)
    with open(destino / "corridas.jsonl", "w", encoding="utf-8") as f:
        for c in corridas:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    meta = {"etiqueta": etiqueta, "modo": modo, "fecha_ejecucion": date.today().isoformat(),
            "correcciones_ep3": CORRECCIONES_EP3, "disyuntor_llm": LLM_DISYUNTOR,
            "llm_configurado": getattr(agente, "chat", None) is not None or args.falla_llm,
            "falla_llm_inyectada": args.falla_llm, "falla_rag_inyectada": args.falla_rag,
            "repeticiones": args.reps, "casos": len(escenarios),
            "duracion_total_s": duracion, "carga_agente_s": carga_s, "memoria_pico_proceso_mb": pico_proceso_mb,
            "llm_fallos_acumulados": ESTADO_LLM.fallos, "llm_ultimo_error": ESTADO_LLM.ultimo_error}
    resumen = resumir(corridas, turnos, meta)
    (destino / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

    p, c, e, lt = resumen["precision"], resumen["consistencia"], resumen["errores"], resumen["latencia_ms"]["turno"]
    print(f"\n=== Observabilidad · {etiqueta} ===")
    print(f"Conversaciones: {resumen['conversaciones']} · turnos: {resumen['turnos']} · duración: {duracion} s")
    print(f"Precisión: {p['global']:.1%} · consistencia: {c['global']:.1%} · "
          f"determinismo entre repeticiones: {c['determinismo_entre_repeticiones']:.1%}")
    print(f"Turnos con error: {e['tasa_turnos_con_error']:.1%} · errores de herramientas: "
          f"{(e['tasa_error_herramientas'] or 0):.1%} · errores LLM: {e['llm_errores']} · "
          f"falsos positivos del guardrail: {e['falsos_positivos_guardrail']}")
    print(f"Latencia por turno: p50 {lt['p50']} ms · p95 {lt['p95']} ms · máx {lt['max']} ms")
    fallidos = sorted({x["caso"] for x in corridas if not x["correcto"]})
    print("Casos con fallas:", ", ".join(fallidos) if fallidos else "ninguno")
    print(f"Resultados en {destino.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
