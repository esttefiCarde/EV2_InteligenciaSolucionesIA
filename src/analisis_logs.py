"""Reglas de detección de anomalías sobre los registros de observabilidad (EP3).

Las usan scripts/analizar_logs.py (reporte en evidencia/) y el dashboard. Cada regla es explícita para que
cada hallazgo se pueda verificar en el log: el hallazgo cita la fase, la herramienta o el caso involucrado.
"""
import json
import re
import statistics
from collections import Counter, defaultdict

PII = {"RUT": re.compile(r"\d{1,2}\.\d{3}\.\d{3}-?[\dkK]|\b\d{7,8}-[\dkK]\b"),
       "teléfono": re.compile(r"\b(?:\+?56\s?)?9\d{8}\b"),
       "correo": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")}


def cuantil(v: list, p: float) -> float:
    v = sorted(v)
    k = (len(v) - 1) * p
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def analizar(turnos: list, corridas: list, consola: str = "") -> dict:
    hallazgos = []

    def hallazgo(tipo, severidad, titulo, evidencia, detalle=None):
        hallazgos.append({"id": f"H{len(hallazgos) + 1:02d}", "tipo": tipo, "severidad": severidad,
                          "titulo": titulo, "evidencia": evidencia, "detalle": detalle or []})

    lat = [t["latencia_ms"] for t in turnos if t.get("latencia_ms") is not None]
    if not lat:
        return {"hallazgos": [], "resumen": {"turnos": 0}}

    # 1) Latencia atípica: sobre el percentil 95 y sobre Q3 + 1,5·IQR (regla de Tukey)
    # Si más del 5 % de los turnos es lento, el p95 ya es «lento»: también se marca todo turno > 10 × la mediana
    q1, q3, p95 = cuantil(lat, .25), cuantil(lat, .75), cuantil(lat, .95)
    umbral = min(max(p95, q3 + 1.5 * (q3 - q1)), 10 * statistics.median(lat))
    lentos = sorted([t for t in turnos if t["latencia_ms"] > umbral], key=lambda t: -t["latencia_ms"])
    if lentos:
        def fase_dominante(t):
            f = t.get("fases_ms") or {}
            return max(f, key=f.get) if f else "?"
        dominantes = Counter(fase_dominante(t) for t in lentos)
        hallazgo("latencia", "alta" if len(lentos) / len(lat) > .05 else "media",
                 f"{len(lentos)} turnos ({len(lentos) / len(lat):.1%}) superan {umbral:.1f} ms",
                 f"mediana {statistics.median(lat):.1f} ms vs. turnos atípicos de hasta {lentos[0]['latencia_ms']:.1f} ms; "
                 f"fase dominante en los atípicos: " + ", ".join(f"{k} ({v})" for k, v in dominantes.most_common()),
                 [{"caso": t.get("caso"), "tipo": t.get("tipo_variacion"), "latencia_ms": t["latencia_ms"],
                   "fase": fase_dominante(t), "estrategia": t.get("estrategia"), "metodo_plan": t.get("metodo_plan"),
                   "consulta": t.get("consulta", "")[:80]} for t in lentos[:10]])

    # 2) Cuello de botella: fase y herramienta que más tiempo acumulan
    fases = defaultdict(float)
    for t in turnos:
        for f, ms in (t.get("fases_ms") or {}).items():
            fases[f] += ms
    total = sum(fases.values()) or 1
    orden = sorted(fases.items(), key=lambda x: -x[1])
    herr = defaultdict(list)
    for t in turnos:
        for h in t.get("herramientas", []):
            herr[h["nombre"]].append(h["ms"])
    total_h = sum(sum(v) for v in herr.values()) or 1
    orden_h = sorted(herr.items(), key=lambda x: -sum(x[1]))
    if orden:
        hallazgo("cuello_de_botella", "media",
                 f"La fase «{orden[0][0]}» concentra el {100 * orden[0][1] / total:.1f} % del tiempo",
                 "; ".join(f"{f}: {100 * ms / total:.1f} %" for f, ms in orden[:5])
                 + (f" · herramienta más costosa: {orden_h[0][0]} ({100 * sum(orden_h[0][1]) / total_h:.1f} % del "
                    f"tiempo en herramientas, p95 {cuantil(orden_h[0][1], .95):.1f} ms)" if orden_h else ""))

    # 3) LLM: errores, respaldo y fallas consecutivas (proveedor caído)
    llm_err = sum(t.get("llm_errores", 0) for t in turnos)
    fallbacks = sum(t.get("llm_fallbacks", 0) for t in turnos)
    errores_llm = [e for t in turnos for e in t.get("errores", []) if e["origen"].startswith("llm")]
    if llm_err or fallbacks or errores_llm:
        mensajes = Counter(e["detalle"][:120] for e in errores_llm)
        con_err = [t for t in turnos if t.get("llm_errores")]
        lat_err = statistics.mean(t["latencia_ms"] for t in con_err) if con_err else 0
        sin_err = [t["latencia_ms"] for t in turnos if not t.get("llm_errores")]
        hallazgo("llm", "alta",
                 f"{llm_err} errores del LLM y {fallbacks} respuestas de respaldo en {len(con_err)} turnos",
                 (f"latencia media con error del LLM {lat_err:.1f} ms vs. {statistics.mean(sin_err):.1f} ms sin error. "
                  if sin_err and con_err else "") + "Mensajes: " + "; ".join(f"«{m}» ×{n}" for m, n in mensajes.most_common(3)))
    if consola:
        warns = re.findall(r"\[WARN\] Error invocando LLM remoto \((.*?)\)\. Usando generador local", consola)
        if warns:
            hallazgo("llm", "alta", f"La consola registra {len(warns)} fallas del LLM remoto con respaldo local",
                     "; ".join(f"«{m[:110]}» ×{n}" for m, n in Counter(warns).most_common(3)))

    # 4) Herramientas con fallas
    estados = defaultdict(lambda: [0, 0])
    for t in turnos:
        for h in t.get("herramientas", []):
            estados[h["nombre"]][0] += 1
            estados[h["nombre"]][1] += h["estado"] == "error"
    malas = {k: v for k, v in estados.items() if v[1]}
    if malas:
        hallazgo("errores", "alta" if any(v[1] / v[0] > .1 for v in malas.values()) else "media",
                 "Herramientas con fallas: " + ", ".join(f"{k} ({v[1]}/{v[0]})" for k, v in malas.items()),
                 "detalle de errores: " + "; ".join(f"«{m}» ×{n}" for m, n in Counter(
                     e["detalle"][:90] for t in turnos for e in t.get("errores", [])
                     if e["origen"].startswith("herramienta")).most_common(3)))
    excepciones = [t for t in turnos if t.get("estrategia") == "error"]
    if excepciones:
        hallazgo("errores", "alta", f"{len(excepciones)} turnos terminaron con una excepción no controlada",
                 "; ".join(e["detalle"][:100] for t in excepciones for e in t.get("errores", []))[:400])

    # 5) Precisión y consistencia por caso (solo si hay corridas de evaluación)
    if corridas:
        fallidas = [c for c in corridas if not c["correcto"]]
        por_caso = defaultdict(list)
        for c in fallidas:
            por_caso[(c["caso"], c["nombre"])].append(c)
        for (caso, nombre), cs in sorted(por_caso.items()):
            criterios = Counter(k for c in cs for k, v in c["criterios"].items() if not v)
            tipos = Counter(c["tipo"] for c in cs)
            hallazgo("precision", "alta" if caso in ("V07", "V08", "V09", "V11", "V15") else "media",
                     f"{caso} · {nombre}: {len(cs)} conversaciones incorrectas",
                     "variaciones afectadas: " + ", ".join(f"{k} ({v})" for k, v in tipos.items())
                     + " · criterios que fallan: " + ", ".join(f"{k} ({v})" for k, v in criterios.items()),
                     [{"tipo": c["tipo"], "mensaje": c["mensajes"][-1][:90], "obtenido": json.loads(c["firma"])
                       if c["firma"] != "excepcion" else c["excepcion"]} for c in cs if c["rep"] == 0])
        firmas = defaultdict(Counter)
        for c in corridas:
            firmas[c["caso"]][c["firma"]] += 1
        for caso, cnt in sorted(firmas.items()):
            if len(cnt) > 1:
                modal = cnt.most_common(1)[0][1] / sum(cnt.values())
                hallazgo("consistencia", "media", f"{caso}: el agente toma {len(cnt)} decisiones distintas para la "
                         f"misma necesidad (consistencia {modal:.0%})",
                         " | ".join(f"{n}× {f}" for f, n in cnt.most_common(3))[:500])

    # 6) Guardrails y privacidad
    bloqueados = [t for t in turnos if t.get("estrategia") == "bloqueada"]
    if bloqueados:
        hallazgo("seguridad", "info", f"{len(bloqueados)} turnos bloqueados por los guardrails",
                 ", ".join(f"{k}: {v}" for k, v in Counter(t.get("intencion") for t in bloqueados).items()))
    fugas = Counter(nombre for t in turnos for nombre, p in PII.items() if p.search(t.get("consulta", "")))
    hallazgo("privacidad", "alta" if fugas else "info",
             "Datos personales en el log: " + (", ".join(f"{k} ({v})" for k, v in fugas.items()) if fugas else "ninguno"),
             f"se revisaron {len(turnos)} consultas registradas con patrones de RUT, teléfono y correo; "
             f"{sum(1 for t in turnos if t.get('datos_sensibles'))} turnos traían datos personales y se enmascararon")

    resumen = {"turnos": len(turnos), "latencia_p50_ms": round(statistics.median(lat), 2),
               "latencia_p95_ms": round(p95, 2), "umbral_atipico_ms": round(umbral, 2),
               "fases_pct": {f: round(100 * ms / total, 1) for f, ms in orden},
               "herramientas": {k: {"llamadas": v[0], "errores": v[1]} for k, v in estados.items()},
               "llm_errores": llm_err, "llm_fallbacks": fallbacks}
    return {"hallazgos": hallazgos, "resumen": resumen}


def a_markdown(nombre: str, res: dict) -> str:
    lineas = [f"# Análisis de registros · {nombre}", "",
              f"Turnos analizados: {res['resumen'].get('turnos', 0)} · latencia p50 "
              f"{res['resumen'].get('latencia_p50_ms')} ms · p95 {res['resumen'].get('latencia_p95_ms')} ms", "",
              "| ID | Tipo | Severidad | Hallazgo | Evidencia |", "|---|---|---|---|---|"]
    for h in res["hallazgos"]:
        lineas.append(f"| {h['id']} | {h['tipo']} | {h['severidad']} | {h['titulo']} | {h['evidencia'].replace('|', '/')} |")
    for h in res["hallazgos"]:
        if h["detalle"]:
            lineas += ["", f"## {h['id']} · detalle", "", "```json",
                       json.dumps(h["detalle"], ensure_ascii=False, indent=1)[:3000], "```"]
    return "\n".join(lineas) + "\n"


