"""Observabilidad del agente (EP3): métricas por turno, por fase del flujo y por herramienta.

Cada turno del agente produce un registro en logs/observabilidad.jsonl con:
- latencia total y por fase (guardrails, recordar, react, planificar, ejecutar, sintetizar, memorizar);
- latencia y estado (ok / error) de cada herramienta ejecutada;
- uso de recursos: tiempo de CPU y memoria pico del turno (si tracemalloc está activo);
- uso del LLM: llamadas, errores, respuestas de respaldo (fallback) y si el LLM estaba disponible;
- errores del turno y el resultado de la decisión (intención, estrategia, plan, derivación, pausa).

Privacidad: la consulta llega ya enmascarada (sin RUT, correo ni teléfono), se recorta y el
usuario y la sesión se registran como un hash corto, no como el alias.
"""
import hashlib
import json
import time
import tracemalloc
import uuid
from pathlib import Path
from typing import Optional

VERSION_REGISTRO = "ep3-v1"


def anonimo(valor: str) -> str:
    """Hash corto y estable: permite agrupar turnos de un mismo estudiante sin guardar su alias."""
    return hashlib.sha256(str(valor).encode("utf-8")).hexdigest()[:10]


class MedidorTurno:
    """Cronómetro de un turno. `marcar(fase)` suma a esa fase el tiempo transcurrido desde la marca
    anterior, así el total de las fases coincide con la latencia del turno."""

    def __init__(self):
        self.t0 = self._marca = time.perf_counter()
        self.cpu0 = time.process_time()
        self.fases: dict = {}
        self.herramientas: list = []
        self.errores: list = []
        self.memoria_activa = tracemalloc.is_tracing()
        if self.memoria_activa:
            tracemalloc.reset_peak()

    def marcar(self, fase: str) -> None:
        ahora = time.perf_counter()
        self.fases[fase] = self.fases.get(fase, 0.0) + (ahora - self._marca) * 1000
        self._marca = ahora

    def herramienta(self, nombre: str, ms: float, error: Optional[str] = None) -> None:
        self.herramientas.append({"nombre": nombre, "ms": round(ms, 2), "estado": "error" if error else "ok"})
        if error:
            self.error(f"herramienta:{nombre}", error)

    def error(self, origen: str, detalle: str) -> None:
        self.errores.append({"origen": origen, "detalle": str(detalle)[:200]})

    def cerrar(self) -> dict:
        self.marcar("cierre")
        pico = tracemalloc.get_traced_memory()[1] if self.memoria_activa else None
        return {
            "latencia_ms": round((time.perf_counter() - self.t0) * 1000, 2),
            "cpu_ms": round((time.process_time() - self.cpu0) * 1000, 2),
            "mem_pico_kb": round(pico / 1024, 1) if pico is not None else None,
            "fases_ms": {k: round(v, 2) for k, v in self.fases.items()},
            "herramientas": self.herramientas,
            "errores": self.errores,
        }


def registro_turno(consulta: str, r, metricas: dict, usuario: str, sesion: str, llm: dict,
                   etiquetas: Optional[dict] = None) -> dict:
    """Arma el evento de observabilidad de un turno (sin datos personales)."""
    return {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "version": VERSION_REGISTRO,
        "turno_id": uuid.uuid4().hex[:12],
        "usuario": anonimo(usuario),
        "sesion": anonimo(f"{usuario}::{sesion}"),
        **(etiquetas or {}),
        "consulta": consulta[:200],
        "intencion": r.intencion,
        "estrategia": r.estrategia,
        "metodo_plan": r.metodo_plan,
        "plan": [f"{p['herramienta']}:{p.get('estado', '')}" for p in r.plan],
        "replanes": r.replanes,
        "esperando": r.esperando,
        "derivado": r.derivado,
        "n_fuentes": len(r.fuentes),
        "datos_sensibles": list(r.datos_sensibles),
        **llm,
        **metricas,
    }


def escribir(evento: dict, ruta: Path) -> None:
    """Agrega una línea JSON al log. Nunca interrumpe la atención al estudiante."""
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(evento, ensure_ascii=False) + "\n")
    except OSError:
        pass


def leer(ruta: Path) -> list:
    """Lee un log JSONL e ignora líneas dañadas (un corte de luz no debe romper el dashboard)."""
    eventos = []
    if not Path(ruta).exists():
        return eventos
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            try:
                eventos.append(json.loads(linea))
            except json.JSONDecodeError:
                continue
    return eventos
