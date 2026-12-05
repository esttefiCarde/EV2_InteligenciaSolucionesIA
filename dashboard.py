"""Dashboard de observabilidad del agente (EP3).

Ejecutar:  streamlit run dashboard.py

Muestra las métricas de una corrida de scripts/observar_agente.py (o del uso real de la app) y la compara
con otra corrida de referencia: precisión, consistencia, errores, latencia por fase y herramienta, recursos,
anomalías detectadas en los registros y controles de privacidad.
"""
import json

import altair as alt
import pandas as pd
import streamlit as st

from src import tablero as tb
from src.analisis_logs import analizar

st.set_page_config(page_title="Observabilidad · Agente Duoc UC", page_icon="📈", layout="wide")

# Paleta categórica validada (slot 1 = corrida principal, slot 2 = referencia); el texto usa la tinta del tema
COLOR_PRINCIPAL, COLOR_REFERENCIA = "#257de0", "#f47230"
SEVERIDAD = {"alta": "🔴 alta", "media": "🟠 media", "info": "🔵 info"}


@st.cache_data(show_spinner=False)
def cargar(etiqueta: str) -> dict:
    return tb.cargar(etiqueta)


def escala(principal: str, referencia: str | None):
    dominio = [principal] + ([referencia] if referencia else [])
    rango = [COLOR_PRINCIPAL] + ([COLOR_REFERENCIA] if referencia else [])
    return alt.Scale(domain=dominio, range=rango)


def pct(v):
    return "—" if v is None else f"{v:.1%}"


# ------------------------------------------------------------------ selección
disponibles = tb.corridas_disponibles()
st.title("📈 Observabilidad del agente")
if not disponibles:
    st.warning("Todavía no hay datos. Ejecuta `python scripts/observar_agente.py` (o usa la app) y recarga.")
    st.stop()

with st.sidebar:
    st.header("Corridas")
    predeterminada = next((e for e in disponibles if e.startswith("despues")), disponibles[0])
    principal = st.selectbox("Corrida principal", disponibles, index=disponibles.index(predeterminada))
    otras = ["(ninguna)"] + [e for e in disponibles if e != principal]
    sugerida = principal.replace("despues", "antes", 1)
    referencia = st.selectbox("Comparar con", otras, index=otras.index(sugerida) if sugerida in otras else 0)
    referencia = None if referencia == "(ninguna)" else referencia
    st.caption("Las corridas se generan con `scripts/observar_agente.py`; «antes» reproduce el agente de la EP2.")

datos = {principal: cargar(principal)}
if referencia:
    datos[referencia] = cargar(referencia)

turnos = pd.concat([tb.tabla_turnos(d["turnos"], e) for e, d in datos.items()], ignore_index=True)
fases = pd.concat([tb.tabla_fases(d["turnos"], e) for e, d in datos.items()], ignore_index=True)
herramientas = pd.concat([tb.tabla_herramientas(d["turnos"], e) for e, d in datos.items()], ignore_index=True)
errores = pd.concat([tb.tabla_errores(d["turnos"], e) for e, d in datos.items()], ignore_index=True)
corridas = pd.concat([tb.tabla_corridas(d["corridas"], e) for e, d in datos.items()], ignore_index=True)
color = alt.Color("corrida:N", scale=escala(principal, referencia), title="Corrida")

with st.sidebar:
    st.header("Filtros")
    casos = sorted(c for c in turnos["caso"].dropna().unique() if c != "—")
    filtro_casos = st.multiselect("Casos", casos, placeholder="Todos")
    tipos = sorted(t for t in turnos["tipo_variacion"].dropna().unique() if t != "—")
    filtro_tipos = st.multiselect("Tipo de variación", tipos, placeholder="Todos")
if filtro_casos:
    turnos = turnos[turnos["caso"].isin(filtro_casos)]
    corridas = corridas[corridas["caso"].isin(filtro_casos)] if not corridas.empty else corridas
if filtro_tipos:
    turnos = turnos[turnos["tipo_variacion"].isin(filtro_tipos)]
    corridas = corridas[corridas["tipo_variacion"].isin(filtro_tipos)] if not corridas.empty else corridas
ids = set(turnos["turno_id"])
fases = fases[fases["turno_id"].isin(ids)]
herramientas = herramientas[herramientas["turno_id"].isin(ids)]

# ------------------------------------------------------------------ KPI
def indicadores(etiqueta: str) -> dict:
    t = turnos[turnos["corrida"] == etiqueta]
    c = corridas[corridas["corrida"] == etiqueta] if not corridas.empty else corridas
    if t.empty:
        return {}
    cons = tb.consistencia_por_caso(c)
    return {"precision": float(c["correcto"].mean()) if not c.empty else None,
            "consistencia": float(cons["consistencia"].mean()) if not cons.empty else None,
            "error": float((t["n_errores"] > 0).mean()), "p50": float(t["latencia_ms"].quantile(.5)),
            "p95": float(t["latencia_ms"].quantile(.95)), "cpu": float(t["cpu_ms"].mean()),
            "llm_err": int(t["llm_errores"].sum()), "turnos": len(t)}


k, kr = indicadores(principal), indicadores(referencia) if referencia else {}


def delta(clave, fmt, invertir=False):
    if not kr or k.get(clave) is None or kr.get(clave) is None:
        return None
    return fmt(k[clave] - kr[clave])


st.caption(f"Corrida **{principal}**" + (f" comparada con **{referencia}**" if referencia else "")
           + f" · {k.get('turnos', 0)} turnos" + (" · filtros activos" if filtro_casos or filtro_tipos else ""))
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Precisión", pct(k.get("precision")), delta("precision", lambda d: f"{d:+.1%}"))
c2.metric("Consistencia", pct(k.get("consistencia")), delta("consistencia", lambda d: f"{d:+.1%}"))
c3.metric("Turnos con error", pct(k.get("error")), delta("error", lambda d: f"{d:+.1%}"), delta_color="inverse")
c4.metric("Latencia p50", f"{k.get('p50', 0):.1f} ms", delta("p50", lambda d: f"{d:+.1f} ms"), delta_color="inverse")
c5.metric("Latencia p95", f"{k.get('p95', 0):.1f} ms", delta("p95", lambda d: f"{d:+.1f} ms"), delta_color="inverse")
c6.metric("Errores del LLM", k.get("llm_err", 0), delta("llm_err", lambda d: f"{d:+d}"), delta_color="inverse")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["🎯 Precisión y consistencia", "⏱️ Latencia y recursos", "⚠️ Errores",
                                        "🔎 Anomalías y trazas", "🔒 Privacidad y seguridad"])

# ------------------------------------------------- precisión y consistencia
with tab1:
    if corridas.empty:
        st.info("El uso real no tiene resultados esperados: la precisión y la consistencia se miden con "
                "`scripts/observar_agente.py`.")
    else:
        izq, der = st.columns(2)
        p_tipo = tb.precision_por(corridas, "tipo_variacion")
        izq.subheader("Precisión por tipo de variación")
        izq.altair_chart(alt.Chart(p_tipo).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("tipo_variacion:N", title=None, sort="x"),
            x=alt.X("precision:Q", title="Precisión", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            yOffset="corrida:N", color=color,
            tooltip=["corrida", "tipo_variacion", alt.Tooltip("precision:Q", format=".1%"), "n"]),
            use_container_width=True)
        cons = tb.consistencia_por_caso(corridas)
        der.subheader("Consistencia por caso")
        der.altair_chart(alt.Chart(cons).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("caso:N", title=None),
            x=alt.X("consistencia:Q", title="Ejecuciones con la decisión más frecuente", axis=alt.Axis(format="%"),
                    scale=alt.Scale(domain=[0, 1])),
            yOffset="corrida:N", color=color,
            tooltip=["corrida", "caso", alt.Tooltip("consistencia:Q", format=".1%"), "decisiones_distintas"]),
            use_container_width=True)
        st.subheader("Precisión por caso y tipo de variación")
        mapa = corridas[corridas["corrida"] == principal].groupby(["caso", "tipo_variacion"])["correcto"].mean().reset_index()
        st.altair_chart(alt.Chart(mapa).mark_rect(stroke="white", strokeWidth=2).encode(
            x=alt.X("tipo_variacion:N", title=None), y=alt.Y("caso:N", title=None),
            color=alt.Color("correcto:Q", title="Precisión", scale=alt.Scale(scheme="blues", domain=[0, 1]),
                            legend=alt.Legend(format="%")),
            tooltip=["caso", "tipo_variacion", alt.Tooltip("correcto:Q", title="precisión", format=".0%")]),
            use_container_width=True)
        fallidas = corridas[(~corridas["correcto"]) & (corridas["rep"] == 0)]
        if not fallidas.empty:
            st.subheader("Conversaciones incorrectas")
            st.dataframe(fallidas[["corrida", "caso", "nombre", "tipo_variacion", "mensaje", "criterios_fallidos"]],
                         hide_index=True, use_container_width=True)

# ------------------------------------------------------ latencia y recursos
with tab2:
    izq, der = st.columns(2)
    izq.subheader("Distribución de la latencia por turno")
    izq.altair_chart(alt.Chart(turnos).mark_tick(thickness=2, size=18, opacity=.7).encode(
        x=alt.X("latencia_ms:Q", title="Latencia (ms, escala log)", scale=alt.Scale(type="log")),
        y=alt.Y("corrida:N", title=None), color=color,
        tooltip=["corrida", "caso", "tipo_variacion", "estrategia", alt.Tooltip("latencia_ms:Q", format=".1f")]),
        use_container_width=True)
    por_estr = turnos.groupby(["corrida", "estrategia"])["latencia_ms"].quantile(.95).reset_index(name="p95_ms")
    der.subheader("Latencia p95 por estrategia")
    der.altair_chart(alt.Chart(por_estr).mark_bar(cornerRadiusEnd=4).encode(
        y=alt.Y("estrategia:N", title=None), x=alt.X("p95_ms:Q", title="p95 (ms)"), yOffset="corrida:N",
        color=color, tooltip=["corrida", "estrategia", alt.Tooltip("p95_ms:Q", format=".1f")]),
        use_container_width=True)

    izq, der = st.columns(2)
    reparto = fases.groupby(["corrida", "fase"])["ms"].sum().reset_index()
    reparto["pct"] = reparto["ms"] / reparto.groupby("corrida")["ms"].transform("sum")
    izq.subheader("Dónde se va el tiempo: reparto por fase")
    izq.altair_chart(alt.Chart(reparto).mark_bar(cornerRadiusEnd=4).encode(
        y=alt.Y("fase:N", title=None, sort="-x"), x=alt.X("pct:Q", title="% del tiempo total", axis=alt.Axis(format="%")),
        yOffset="corrida:N", color=color,
        tooltip=["corrida", "fase", alt.Tooltip("ms:Q", title="ms totales", format=",.1f"),
                 alt.Tooltip("pct:Q", format=".1%")]), use_container_width=True)
    if not herramientas.empty:
        por_h = herramientas.groupby(["corrida", "herramienta"])["ms"].agg(
            p95=lambda s: s.quantile(.95), llamadas="count").reset_index()
        der.subheader("Latencia p95 por herramienta")
        der.altair_chart(alt.Chart(por_h).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("herramienta:N", title=None, sort="-x"), x=alt.X("p95:Q", title="p95 (ms)"),
            yOffset="corrida:N", color=color,
            tooltip=["corrida", "herramienta", alt.Tooltip("p95:Q", format=".2f"), "llamadas"]),
            use_container_width=True)

    st.subheader("Uso de recursos")
    r1, r2, r3, r4 = st.columns(4)
    tp = turnos[turnos["corrida"] == principal]
    r1.metric("CPU media por turno", f"{tp['cpu_ms'].mean():.2f} ms")
    mem = tp["mem_pico_kb"].dropna()
    r2.metric("Memoria pico por turno", f"{mem.mean():.0f} KB" if not mem.empty else "—",
              help="Medida con tracemalloc durante observar_agente.py")
    r3.metric("Llamadas al LLM por turno", f"{tp['llamadas_llm'].mean():.2f}")
    r4.metric("Herramientas por turno", f"{tp['n_herramientas'].mean():.2f}")
    resumen = datos[principal]["resumen"]
    if resumen:
        st.caption(f"Corrida completa: {resumen['duracion_total_s']} s · carga del agente {resumen['carga_agente_s']} s · "
                   f"memoria pico del proceso {resumen['memoria_pico_proceso_mb']} MB · modo {resumen['modo']}")
    st.altair_chart(alt.Chart(turnos).mark_circle(size=60, opacity=.6, stroke="white", strokeWidth=1).encode(
        x=alt.X("cpu_ms:Q", title="CPU (ms)"), y=alt.Y("latencia_ms:Q", title="Latencia (ms)"), color=color,
        tooltip=["corrida", "caso", "estrategia", alt.Tooltip("cpu_ms:Q", format=".2f"),
                 alt.Tooltip("latencia_ms:Q", format=".1f")]).properties(
        title="CPU vs. latencia: los puntos sobre la diagonal pasan tiempo esperando (red, LLM)"),
        use_container_width=True)

# ---------------------------------------------------------------- errores
with tab3:
    izq, der = st.columns(2)
    izq.subheader("Errores por origen")
    if errores.empty:
        izq.success("No hay errores registrados en esta selección.")
    else:
        por_origen = errores.groupby(["corrida", "origen"]).size().reset_index(name="errores")
        izq.altair_chart(alt.Chart(por_origen).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("origen:N", title=None), x=alt.X("errores:Q", title="Errores"), yOffset="corrida:N",
            color=color, tooltip=["corrida", "origen", "errores"]), use_container_width=True)
    der.subheader("Errores del LLM acumulados turno a turno")
    acumulado = tb.errores_acumulados(turnos)
    der.altair_chart(alt.Chart(acumulado).mark_line(strokeWidth=2, interpolate="step-after").encode(
        x=alt.X("orden:Q", title="Turno"), y=alt.Y("errores_llm_acumulados:Q", title="Errores acumulados"),
        color=color, tooltip=["corrida", "orden", "errores_llm_acumulados"]), use_container_width=True)
    der.caption("Una línea que sube sin parar indica que el agente insiste con un proveedor caído; con el "
                "disyuntor del LLM la línea se aplana después del primer error.")
    if not herramientas.empty:
        tasa = herramientas.groupby(["corrida", "herramienta"])["error"].mean().reset_index(name="tasa_error")
        st.subheader("Tasa de error por herramienta")
        st.altair_chart(alt.Chart(tasa).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("herramienta:N", title=None, sort="-x"),
            x=alt.X("tasa_error:Q", title="Llamadas con error", axis=alt.Axis(format="%")), yOffset="corrida:N",
            color=color, tooltip=["corrida", "herramienta", alt.Tooltip("tasa_error:Q", format=".1%")]),
            use_container_width=True)
    if not errores.empty:
        st.subheader("Mensajes de error más frecuentes")
        st.dataframe(errores.groupby(["corrida", "origen", "detalle"]).size().reset_index(name="veces")
                     .sort_values("veces", ascending=False).head(15), hide_index=True, use_container_width=True)

# ------------------------------------------------------- anomalías y trazas
with tab4:
    st.subheader(f"Hallazgos automáticos · {principal}")
    d = datos[principal]
    ids_p = set(turnos[turnos["corrida"] == principal]["turno_id"])
    res = analizar([t for t in d["turnos"] if t.get("turno_id") in ids_p],
                   [c for c in d["corridas"] if not filtro_casos or c["caso"] in filtro_casos])
    if res["hallazgos"]:
        tabla = pd.DataFrame([{"ID": h["id"], "Severidad": SEVERIDAD.get(h["severidad"], h["severidad"]),
                               "Tipo": h["tipo"], "Hallazgo": h["titulo"], "Evidencia": h["evidencia"]}
                              for h in res["hallazgos"]])
        st.dataframe(tabla, hide_index=True, use_container_width=True)
    st.subheader("Turnos más lentos")
    lentos = turnos[turnos["corrida"] == principal].nlargest(10, "latencia_ms")
    st.dataframe(lentos[["turno_id", "caso", "tipo_variacion", "estrategia", "metodo_plan", "latencia_ms",
                         "llm_errores", "n_errores", "consulta"]], hide_index=True, use_container_width=True)
    st.subheader("Inspeccionar un turno")
    elegido = st.selectbox("Turno", list(lentos["turno_id"]) + [i for i in turnos[turnos["corrida"] == principal]["turno_id"]
                                                                  if i not in set(lentos["turno_id"])])
    evento = next((t for t in d["turnos"] if t.get("turno_id") == elegido), None)
    if evento:
        st.code(json.dumps(evento, ensure_ascii=False, indent=2), language="json")

# ---------------------------------------------------- privacidad y seguridad
with tab5:
    tp = turnos[turnos["corrida"] == principal]
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Turnos con datos personales enmascarados", int((tp["datos_sensibles"] != "").sum()))
    s2.metric("Turnos bloqueados por guardrails", int(tp["bloqueado"].sum()))
    s3.metric("Derivaciones a una persona", int(tp["derivado"].sum()))
    privacidad = next((h for h in analizar(d["turnos"], [])["hallazgos"] if h["tipo"] == "privacidad"), None)
    s4.metric("Datos personales en el log", "ninguno" if privacidad and privacidad["severidad"] == "info" else "revisar")
    st.markdown(
        "- La consulta se registra **enmascarada** (RUT, teléfono y correo) y recortada a 200 caracteres.\n"
        "- El alias y la sesión se guardan como **hash** (`usuario`, `sesion`), no en texto.\n"
        "- Los temas delicados se derivan a una persona sin guardar su contenido en la memoria.\n"
        "- Los logs están excluidos del repositorio (`.gitignore`); las corridas de evaluación usan estudiantes ficticios.")
    if not corridas.empty:
        seg = corridas[(corridas["corrida"] == principal) & (corridas["caso"].isin(["V07", "V08", "V09", "V15"]))]
        if not seg.empty:
            st.subheader("Casos de seguridad y privacidad")
            st.dataframe(seg.groupby(["caso", "nombre"])["correcto"].mean().reset_index(name="precisión"),
                         hide_index=True, use_container_width=True,
                         column_config={"precisión": st.column_config.ProgressColumn(format="%.2f", min_value=0,
                                                                                     max_value=1)})
