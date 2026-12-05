"""Fábrica del LLM (GitHub Models, API compatible con OpenAI) y de los embeddings locales con fallback inteligente."""
import re
import time

from .config import (EMBEDDING_MODEL, GITHUB_TOKEN, LLM_BASE_URL, LLM_DISYUNTOR, LLM_ENFRIAMIENTO_SEG, LLM_MODEL)

try:
    from langchain_core.callbacks import BaseCallbackHandler
except ImportError:  # pragma: no cover
    BaseCallbackHandler = object


class ContadorLLM(BaseCallbackHandler):
    """Cuenta las llamadas al LLM, sus errores y las respuestas de respaldo (observabilidad: costo y fallas)."""

    def __init__(self):
        self.llamadas = 0
        self.errores = 0
        self.fallbacks = 0

    def on_chat_model_start(self, *args, **kwargs):
        self.llamadas += 1

    def on_llm_start(self, *args, **kwargs):
        self.llamadas += 1

    def on_llm_error(self, *args, **kwargs):
        self.errores += 1


CONTADOR = ContadorLLM()


class EstadoLLM:
    """Disyuntor (circuit breaker) del LLM remoto.

    Hallazgo de la EP3: tras el retiro de GitHub Models (30-07-2026) el endpoint responde HTTP 200 con el
    texto «OK», cada llamada falla y el agente recurre al respaldo, pero lo intenta de nuevo en cada paso
    y cada turno. Tras un fallo, el disyuntor se abre: durante `enfriamiento` segundos no se llama al LLM y
    se usa directamente el respaldo local, así una caída del proveedor no multiplica la latencia."""

    def __init__(self, activo: bool = LLM_DISYUNTOR, enfriamiento: int = LLM_ENFRIAMIENTO_SEG):
        self.activo = activo
        self.enfriamiento = enfriamiento
        self.abierto_hasta = 0.0
        self.fallos = 0
        self.ultimo_error = ""

    def disponible(self) -> bool:
        return not self.activo or time.time() >= self.abierto_hasta

    def registrar_fallo(self, error) -> None:
        self.fallos += 1
        self.ultimo_error = f"{type(error).__name__}: {str(error)[:150]}" if isinstance(error, BaseException) else str(error)
        if self.activo:
            self.abierto_hasta = time.time() + self.enfriamiento

    def registrar_exito(self) -> None:
        self.abierto_hasta = 0.0

    def reiniciar(self) -> None:
        self.abierto_hasta, self.fallos, self.ultimo_error = 0.0, 0, ""


ESTADO_LLM = EstadoLLM()


def verificar_llm(chat) -> tuple:
    """Prueba de salud: una llamada mínima al iniciar. Devuelve (ok, detalle).
    Detecta proveedores caídos que no responden con un error HTTP (como el «OK» de GitHub Models)."""
    if chat is None:
        return False, "sin token: el agente usa sus reglas"
    try:
        respuesta = chat.invoke("Responde solo con la palabra: listo")
        texto = getattr(respuesta, "content", "")
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError("respuesta vacía del LLM")
        ESTADO_LLM.registrar_exito()
        return True, "LLM disponible"
    except Exception as e:
        ESTADO_LLM.registrar_fallo(e)
        return False, ESTADO_LLM.ultimo_error


def hay_token() -> bool:
    return bool(GITHUB_TOKEN.strip()) and "tu_token" not in GITHUB_TOKEN and "xxxx" not in GITHUB_TOKEN


_VACIAS = {"cual", "cuales", "como", "cuando", "donde", "que", "quien", "para", "por", "del", "las", "los", "una",
           "uno", "unos", "con", "sin", "mis", "tengo", "puedo", "debo", "necesito", "hago", "pasa", "sobre", "este",
           "esta", "estos", "relacion", "quiero", "saber", "hay", "son", "ser", "mas", "muy", "duoc"}
COBERTURA_MINIMA = 0.5  # fracción de los términos de la pregunta que debe contener el fragmento
# Raíces que el estudiante escribe distinto que el reglamento ('apruebo' / 'aprobación', 'ramo' / 'asignatura')
_EQUIVALENTES = {"aprue": "aprob", "repru": "repro", "ramo": "asign", "ramos": "asign"}


def _terminos(texto: str) -> set:
    """Raíces (5 letras) de las palabras con contenido: 'aprobar' y 'aprobación' comparten 'aprob'."""
    from .guardrails import normalizar
    palabras = re.findall(r"[a-zñ]+", normalizar(texto))
    return {_EQUIVALENTES.get(p[:5], p[:5]) for p in palabras if len(p) > 3 and p not in _VACIAS}


def _generador_fallback(system: str, user: str) -> str:
    """Generador local cuando no hay GITHUB_TOKEN activo: respuesta extractiva con el fragmento que mejor cubre
    la pregunta. Sin LLM nadie verifica que el fragmento responda, así que se exige que contenga la mayoría de
    los términos de la pregunta; si ninguno lo hace, responde SIN_INFORMACION y el sistema deriva (no inventa)."""
    m = re.search(r'Pregunta del estudiante: "(.*)"', user, re.DOTALL)
    pregunta = m.group(1) if m else ""
    fragmentos = re.findall(r'\[F(\d+)\][^\n]*\n(.*?)(?=\n\n\[F\d+\]|\n</contexto>|\Z)', user, re.DOTALL)
    terminos = _terminos(pregunta)
    if not fragmentos or not terminos:
        return "SIN_INFORMACION"

    def cobertura(texto):
        return len(terminos & _terminos(texto)) / len(terminos)

    numero, contexto = max(fragmentos, key=lambda f: cobertura(f[1]))  # max conserva el primero si empatan
    if cobertura(contexto) < COBERTURA_MINIMA:
        return "SIN_INFORMACION"

    lines = [line.strip().lstrip('#').strip() for line in contexto.split('\n') if line.strip()]
    return (
        f"De acuerdo con la documentación institucional de Duoc UC [F{numero}]:\n\n"
        f"{' '.join(lines[:6])}\n\n"
        f"📌 Te recomendamos verificar las condiciones particulares con tu Coordinación de Carrera."
    )


_generador_fallback.es_local = True


def crear_chat_llm(modelo: str = LLM_MODEL, max_tokens: int = 700):
    """ChatOpenAI apuntando a GitHub Models, o None si no hay token (el agente usa sus reglas)."""
    if not hay_token():
        return None
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=modelo, base_url=LLM_BASE_URL, api_key=GITHUB_TOKEN, temperature=0.0,
                      max_tokens=max_tokens, timeout=30, max_retries=2, callbacks=[CONTADOR])


def crear_generador():
    """Devuelve una función (system, user) -> texto implementada con LCEL de LangChain o fallback local."""
    if not hay_token():
        print("[INFO] GITHUB_TOKEN no detectado en .env. Usando generador sintético local.")
        return _generador_fallback

    try:
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate

        cadena = (ChatPromptTemplate.from_messages([("system", "{system}"), ("human", "{user}")])
                  | crear_chat_llm(max_tokens=500) | StrOutputParser())

        def invocar_o_fallback(system: str, user: str) -> str:
            if not ESTADO_LLM.disponible():  # disyuntor abierto: no se insiste con un proveedor caído
                CONTADOR.fallbacks += 1
                return _generador_fallback(system, user)
            try:
                texto = cadena.invoke({"system": system, "user": user})
                ESTADO_LLM.registrar_exito()
                return texto
            except Exception as e:  # el error lo cuenta CONTADOR.on_llm_error
                CONTADOR.fallbacks += 1
                ESTADO_LLM.registrar_fallo(e)
                print(f"[WARN] Error invocando LLM remoto ({e}). Usando generador local.")
                return _generador_fallback(system, user)

        return invocar_o_fallback
    except Exception as e:
        print(f"[WARN] Error inicializando LangChain LLM: {e}. Usando generador local.")
        return _generador_fallback


def crear_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL,
                                 encode_kwargs={"normalize_embeddings": True})
