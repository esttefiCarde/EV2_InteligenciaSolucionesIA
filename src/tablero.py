"""Preparación de datos del dashboard de observabilidad (EP3).

Convierte los registros (turnos.jsonl, corridas.jsonl, resumen.json o el log de uso real) en tablas de pandas
listas para graficar. Está separado de la interfaz para poder probarlo sin Streamlit.
"""
import json
from pathlib import Path
from typing import Optional

import pandas as pd

from .config import OBS_DIR, OBS_LOG_PATH
from .observabilidad import leer

USO_REAL = "uso real (logs/observabilidad.jsonl)"


def corridas_disponibles(obs_dir: Path = OBS_DIR) -> list:
    """Etiquetas de las corridas guardadas por observar_agente.py, más el log de uso real si existe."""
    etiquetas = sorted(p.parent.name for p in Path(obs_dir).glob("*/resumen.json"))
    if Path(OBS_LOG_PATH).exists() and leer(OBS_LOG_PATH):
        etiquetas.append(USO_REAL)
    return etiquetas


def cargar(etiqueta: str, obs_dir: Path = OBS_DIR) -> dict:
    """{'resumen': dict | None, 'turnos': list, 'corridas': list} de una corrida o del uso real."""
    if etiqueta == USO_REAL:
        return {"resumen": None, "turnos": leer(OBS_LOG_PATH), "corridas": []}
    base = Path(obs_dir) / etiqueta
    resumen = json.loads((base / "resumen.json").read_text(encoding="utf-8")) if (base / "resumen.json").exists() else None
    return {"resumen": resumen, "turnos": leer(base / "turnos.jsonl"), "corridas": leer(base / "corridas.jsonl")}


def tabla_turnos(turnos: list, etiqueta: str = "") -> pd.DataFrame:
    filas = []
    for i, t in enumerate(turnos):
        filas.append({
            "corrida": etiqueta, "orden": i, "turno_id": t.get("turno_id"), "ts": t.get("ts"),
            "caso": t.get("caso", "—"), "tipo_variacion": t.get("tipo_variacion", "—"),
            "intencion": t.get("intencion"), "estrategia": t.get("estrategia"), "metodo_plan": t.get("metodo_plan"),
            "latencia_ms": t.get("latencia_ms"), "cpu_ms": t.get("cpu_ms"), "mem_pico_kb": t.get("mem_pico_kb"),
            "llamadas_llm": t.get("llamadas_llm", 0), "llm_errores": t.get("llm_errores", 0),
            "llm_fallbacks": t.get("llm_fallbacks", 0), "n_errores": len(t.get("errores", [])),
            "n_herramientas": len(t.get("herramientas", [])), "derivado": bool(t.get("derivado")),
            "bloqueado": t.get("estrategia") == "bloqueada", "esperando": t.get("esperando"),
            "datos_sensibles": ", ".join(t.get("datos_sensibles", [])), "consulta": t.get("consulta", ""),
        })
    return pd.DataFrame(filas)


def tabla_fases(turnos: list, etiqueta: str = "") -> pd.DataFrame:
    filas = [{"corrida": etiqueta, "turno_id": t.get("turno_id"), "fase": f, "ms": ms}
             for t in turnos for f, ms in (t.get("fases_ms") or {}).items()]
    return pd.DataFrame(filas, columns=["corrida", "turno_id", "fase", "ms"])


def tabla_herramientas(turnos: list, etiqueta: str = "") -> pd.DataFrame:
    filas = [{"corrida": etiqueta, "turno_id": t.get("turno_id"), "herramienta": h["nombre"], "ms": h["ms"],
              "error": h["estado"] == "error"} for t in turnos for h in t.get("herramientas", [])]
    return pd.DataFrame(filas, columns=["corrida", "turno_id", "herramienta", "ms", "error"])


def tabla_errores(turnos: list, etiqueta: str = "") -> pd.DataFrame:
    filas = [{"corrida": etiqueta, "orden": i, "origen": e["origen"].split(":")[0], "detalle": e["detalle"]}
             for i, t in enumerate(turnos) for e in t.get("errores", [])]
    return pd.DataFrame(filas, columns=["corrida", "orden", "origen", "detalle"])


def tabla_corridas(corridas: list, etiqueta: str = "") -> pd.DataFrame:
    filas = [{"corrida": etiqueta, "caso": c["caso"], "nombre": c["nombre"], "tipo_variacion": c["tipo"],
              "variante": c["variante"], "rep": c["rep"], "correcto": c["correcto"], "firma": c["firma"],
              "mensaje": c["mensajes"][-1], "criterios_fallidos": ", ".join(k for k, v in c["criterios"].items() if not v),
              "latencia_ms": c.get("latencia_ms")} for c in corridas]
    return pd.DataFrame(filas)


def precision_por(df_corridas: pd.DataFrame, columna: str) -> pd.DataFrame:
    if df_corridas.empty:
        return pd.DataFrame(columns=["corrida", columna, "precision", "n"])
    g = df_corridas.groupby(["corrida", columna])["correcto"].agg(["mean", "count"]).reset_index()
    return g.rename(columns={"mean": "precision", "count": "n"})


def consistencia_por_caso(df_corridas: pd.DataFrame) -> pd.DataFrame:
    """Fracción de ejecuciones de cada caso que toman la decisión más frecuente (firma modal)."""
    if df_corridas.empty:
        return pd.DataFrame(columns=["corrida", "caso", "consistencia", "decisiones_distintas"])
    filas = []
    for (corrida, caso), g in df_corridas.groupby(["corrida", "caso"]):
        conteo = g["firma"].value_counts()
        filas.append({"corrida": corrida, "caso": caso, "consistencia": conteo.iloc[0] / len(g),
                      "decisiones_distintas": len(conteo)})
    return pd.DataFrame(filas)


def errores_acumulados(df_turnos: pd.DataFrame) -> pd.DataFrame:
    """Errores del LLM acumulados turno a turno: muestra si un proveedor caído se sigue llamando."""
    if df_turnos.empty:
        return pd.DataFrame(columns=["corrida", "orden", "errores_llm_acumulados"])
    df = df_turnos.sort_values(["corrida", "orden"]).copy()
    df["errores_llm_acumulados"] = df.groupby("corrida")["llm_errores"].cumsum()
    return df[["corrida", "orden", "errores_llm_acumulados"]]


def kpis(turnos: list, corridas: list, resumen: Optional[dict] = None) -> dict:
    """Indicadores de la cabecera. Con resumen usa los valores de observar_agente.py; sin él (uso real)
    calcula los que se pueden obtener del log."""
    df = tabla_turnos(turnos)
    if df.empty:
        return {}
    lat = df["latencia_ms"].dropna()
    k = {"turnos": len(df), "latencia_p50_ms": float(lat.quantile(.5)), "latencia_p95_ms": float(lat.quantile(.95)),
         "tasa_turnos_con_error": float((df["n_errores"] > 0).mean()), "cpu_media_ms": float(df["cpu_ms"].mean()),
         "llamadas_llm_por_turno": float(df["llamadas_llm"].mean()), "llm_errores": int(df["llm_errores"].sum()),
         "precision": None, "consistencia": None}
    if resumen:
        k["precision"] = resumen["precision"]["global"]
        k["consistencia"] = resumen["consistencia"]["global"]
    elif corridas:
        dc = tabla_corridas(corridas)
        k["precision"] = float(dc["correcto"].mean())
    return k
