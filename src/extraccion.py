"""Extracción de datos de la consulta con reglas (carrera, porcentajes, asistencia y notas).

Se usa cuando no hay LLM y para completar o verificar los argumentos que propone el LLM. Todo es
determinista: los datos personales que se extraen se usan en el turno y no se guardan."""
import re
from typing import Optional

from .config import CORRECCIONES_EP3
from .guardrails import normalizar

# Sinónimos ordenados del más específico al más general
SINONIMOS_CARRERA = (
    ("Ingeniería en Informática", ("ingenieria en informatica", "ing. en informatica", "ing en informatica",
                                   "informatica")),
    ("Analista Programador", ("analista programador", "analista")),
    ("Ingeniería en Administración", ("ingenieria en administracion", "ing. en administracion",
                                      "ing en administracion", "administracion de empresas", "administracion")),
    ("Contabilidad General", ("contabilidad general", "contabilidad", "contador")),
    ("Enfermería", ("enfermeria",)),
)
_DECLARA_CARRERA = re.compile(
    r"\b(soy de|soy estudiante de|soy alumn[oa] de|estudio|mi carrera es|estoy en|curso|"
    r"me cambie a|me cambie de carrera a|ahora estudio|ahora soy de)\b")


def normalizar_carrera(texto: Optional[str]) -> Optional[str]:
    if not texto:
        return None
    n = normalizar(texto)
    for carrera, sinonimos in SINONIMOS_CARRERA:
        if any(re.search(rf"\b{re.escape(s)}\b", n) for s in sinonimos):
            return carrera
    return None


_RELLENO_CARRERA = re.compile(r"^(?:soy de|soy|de|es|mi carrera es|la carrera de|la carrera es|estudio|curso)\s+")
_RELLENO_TRAS_VERBO = re.compile(r"^(?:la carrera de|en la carrera de|la carrera|la)\s+")


def _sinonimo_al_inicio(texto: str) -> Optional[str]:
    """Carrera cuyo sinónimo aparece al comienzo del texto ('contabilidad general, llevo 72%' → Contabilidad)."""
    for carrera, sinonimos in SINONIMOS_CARRERA:
        if any(re.match(rf"{re.escape(s)}\b", texto) for s in sinonimos):
            return carrera
    return None


def solo_carrera(texto: str) -> bool:
    """True si el mensaje es casi solo el nombre de una carrera (respuesta a '¿de qué carrera eres?')."""
    n = normalizar(texto).strip(" .,!¿?")
    if not CORRECCIONES_EP3:  # comportamiento de la EP2: cualquier mensaje corto que nombre una carrera
        return normalizar_carrera(n) is not None and len(n.split()) <= 5
    # EP3: el mensaje debe ser la carrera (con un relleno opcional), no una frase que la menciona:
    # «hablé con el analista» ya no cambia la carrera del perfil
    n = _RELLENO_CARRERA.sub("", n).strip(" .,!¿?")
    return any(re.fullmatch(rf"{re.escape(s)}(?: general)?", n) for _, sins in SINONIMOS_CARRERA for s in sins)


def carrera_declarada(texto: str) -> Optional[str]:
    """Carrera que el estudiante declara como propia: el verbo de declaración debe ir seguido de la carrera.
    «estudio para el examen de contabilidad» o «curso de enfermería online» no declaran una carrera."""
    n = normalizar(texto)
    for m in _DECLARA_CARRERA.finditer(n):
        resto = _RELLENO_TRAS_VERBO.sub("", n[m.end():].strip())
        carrera = _sinonimo_al_inicio(resto)
        if carrera:
            return carrera
    return None


def extraer_perfil(texto: str) -> dict:
    """Datos de perfil que el estudiante declara de sí mismo (no se infieren de preguntas generales)."""
    datos = {}
    n = normalizar(texto)
    if CORRECCIONES_EP3:
        carrera = carrera_declarada(texto) or (normalizar_carrera(texto) if solo_carrera(texto) else None)
        if carrera:
            datos["carrera"] = carrera
    elif _DECLARA_CARRERA.search(n) or solo_carrera(texto):
        carrera = normalizar_carrera(texto)
        if carrera:
            datos["carrera"] = carrera
    m = re.search(r"\bsede\s+([a-zñ ]{3,40}?)(?=[,.;:?!]| y | pero |$)", n)
    if m:
        datos["sede"] = m.group(1).strip().title()
    if "vespertin" in n:
        datos["jornada"] = "Vespertina"
    elif "diurn" in n:
        datos["jornada"] = "Diurna"
    return datos


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def extraer_porcentaje(texto: str) -> Optional[float]:
    m = re.search(r"(\d{1,3}(?:[.,]\d+)?)\s*(%|por ?ciento)", normalizar(texto))
    if m and 0 <= _num(m.group(1)) <= 100:
        return _num(m.group(1))
    return None


# Palabras que pueden acompañar a un porcentaje en una respuesta corta («llevo como el 72 % de la malla»)
_ACOMPANAN_PORCENTAJE = {"llevo", "tengo", "voy", "en", "el", "un", "como", "aprox", "aproximadamente", "mas", "o",
                         "menos", "cerca", "de", "del", "la", "mi", "malla", "avance", "aprobado", "aprobada", "al",
                         "por", "ciento", "porciento", "creo", "que", "es", "son", "y", "ya", "casi"}


def numero_suelto(texto: str) -> Optional[float]:
    """'72', 'llevo 72' o 'el 72%' como respuesta corta a una pregunta por un porcentaje."""
    n = normalizar(texto).strip()
    m = re.fullmatch(r"\D{0,20}?(\d{1,3}(?:[.,]\d+)?)\s*(%|por ?ciento)?\D{0,20}", n)
    if not m or not 0 <= _num(m.group(1)) <= 100:
        return None
    if CORRECCIONES_EP3:  # EP3: «tengo 3 ramos» no es un porcentaje; solo se aceptan palabras de contexto
        palabras = re.findall(r"[a-zñ]+", n[:m.start(1)] + " " + n[m.end(1):])
        if any(p not in _ACOMPANAN_PORCENTAJE for p in palabras):
            return None
    return _num(m.group(1))


_ASISTENCIA = (
    # "falté a 12 de 30 clases", "he faltado 12 veces de 30"
    re.compile(r"falt\w*\s+(?:a\s+)?(\d{1,3})\s+(?:clases?\s+|veces\s+)?de\s+(?:las?\s+|un total de\s+)?(\d{1,3})"),
    # "tengo 12 inasistencias de 30 clases"
    re.compile(r"(\d{1,3})\s+(?:inasistencias|faltas|ausencias)\s+de\s+(?:un total de\s+)?(\d{1,3})"),
)


def extraer_asistencia(texto: str) -> Optional[dict]:
    n = normalizar(texto)
    for patron in _ASISTENCIA:
        m = patron.search(n)
        if m:
            inasistencias, total = int(m.group(1)), int(m.group(2))
            if 0 < total and inasistencias <= total:
                tipo = "practica" if re.search(r"taller|laboratorio|practic", n) else "teorica"
                return {"clases_totales": total, "inasistencias": inasistencias, "tipo": tipo}
    return None


# "un 3,5 (30%)", "3.5 con 30%", "un 4,2 que vale 20%", "3,8 de 25%"
_NOTA = re.compile(r"\b([1-7](?:[.,]\d{1,2})?)\s*(?:\(|,)?\s*(?:con|que vale|que pesa|de|en una de|en)?\s*"
                   r"(?:un\s+)?(\d{1,3})\s*%")


# EP3: la nota debe terminar en un límite de palabra; antes «llevo 72%» se leía como nota 7 con 2 %
_NOTA_EP3 = re.compile(r"(?<![\d.,])([1-7](?:[.,]\d{1,2})?)(?![\d%])\s*(?:\(|,)?\s*(?:con|que vale|que pesa|de|en una de|en)?\s*"
                       r"(?:un\s+)?(\d{1,3})\s*%")


def extraer_notas(texto: str) -> Optional[list]:
    notas = []
    for m in (_NOTA_EP3 if CORRECCIONES_EP3 else _NOTA).finditer(normalizar(texto)):
        nota, peso = _num(m.group(1)), float(m.group(2))
        if 1.0 <= nota <= 7.0 and 0 < peso <= 100:
            notas.append({"nota": nota, "ponderacion": peso})
    return notas or None
