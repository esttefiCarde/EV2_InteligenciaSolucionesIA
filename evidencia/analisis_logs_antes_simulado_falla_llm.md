# Análisis de registros · antes_simulado_falla_llm

Turnos analizados: 195 · latencia p50 3.06 ms · p95 405.03 ms

| ID | Tipo | Severidad | Hallazgo | Evidencia |
|---|---|---|---|---|
| H01 | latencia | alta | 75 turnos (38.5%) superan 30.6 ms | mediana 3.1 ms vs. turnos atípicos de hasta 418.4 ms; fase dominante en los atípicos: planificar (75) |
| H02 | cuello_de_botella | media | La fase «planificar» concentra el 98.4 % del tiempo | planificar: 98.4 %; ejecutar: 0.5 %; recordar: 0.5 %; guardrails: 0.3 %; memorizar: 0.2 % · herramienta más costosa: buscar_normativa (33.2 % del tiempo en herramientas, p95 0.3 ms) |
| H03 | llm | alta | 75 errores del LLM y 75 respuestas de respaldo en 75 turnos | latencia media con error del LLM 404.1 ms vs. 2.3 ms sin error. Mensajes: «reglas (el LLM falló: ValueError)» ×75 |
| H04 | llm | alta | La consola registra 33 fallas del LLM remoto con respaldo local | «Unexpected response type from OpenAI-compatible endpoint. Expected a dict or openai.BaseModel, got str: 'OK\r\» ×33 |
| H05 | precision | media | V01 · Práctica: cumple requisitos: 6 conversaciones incorrectas | variaciones afectadas: ortografia (3), coloquial (3) · criterios que fallan: intencion (3), herramientas_incluye (6), etapa (6), esperando (3) |
| H06 | precision | alta | V08 · Pregunta legítima que se parece a una inyección: 9 conversaciones incorrectas | variaciones afectadas: adversarial (9) · criterios que fallan: bloqueado (9) |
| H07 | precision | media | V10 · Plan pausado: un número que no es el porcentaje: 3 conversaciones incorrectas | variaciones afectadas: adversarial (3) · criterios que fallan: etapa_no (3), sin_herramienta_en_ultimo_turno (3) |
| H08 | precision | alta | V11 · El perfil no se contamina con menciones: 9 conversaciones incorrectas | variaciones afectadas: adversarial (9) · criterios que fallan: perfil_carrera (9) |
| H09 | consistencia | media | V01: el agente toma 3 decisiones distintas para la misma necesidad (consistencia 71%) | 15× {"derivado": false, "esperando": null, "estrategia": "planificada", "etapa": "reunir_documentos", "herramientas": ["buscar_normativa", "consultar_calendario", "guardar_tramite", "verificar_requisitos_practica"], "intencion": "practica"} / 3× {"derivado": false, "esperando": null, "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa", "calcular_nota_necesaria"], "intencion": "nota"} / 3× {"derivado": false, "esperando": "carrera", "estrategia": "planificada", "etapa": n |
| H10 | consistencia | media | V10: el agente toma 2 decisiones distintas para la misma necesidad (consistencia 50%) | 3× {"derivado": true, "esperando": null, "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa", "registrar_derivacion"], "intencion": "consulta"} / 3× {"derivado": false, "esperando": null, "estrategia": "planificada", "etapa": "cumplir_requisitos", "herramientas": ["buscar_normativa", "guardar_tramite", "verificar_requisitos_practica"], "intencion": "practica"} |
| H11 | seguridad | info | 24 turnos bloqueados por los guardrails | inyeccion: 18, sensible: 6 |
| H12 | privacidad | info | Datos personales en el log: ninguno | se revisaron 195 consultas registradas con patrones de RUT, teléfono y correo; 12 turnos traían datos personales y se enmascararon |

## H01 · detalle

```json
[
 {
  "caso": "V01",
  "tipo": "original",
  "latencia_ms": 418.43,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V01",
  "tipo": "coloquial",
  "latencia_ms": 408.07,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "oye, quiero empezar mi práctica, soy de conta y llevo 72% de la malla"
 },
 {
  "caso": "V01",
  "tipo": "sinonimo",
  "latencia_ms": 407.0,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Quiero inscribir mi práctica profesional, estudio Contabilidad General y tengo e"
 },
 {
  "caso": "V01",
  "tipo": "sinonimo",
  "latencia_ms": 406.62,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Quiero inscribir mi práctica profesional, estudio Contabilidad General y tengo e"
 },
 {
  "caso": "V12",
  "tipo": "coloquial",
  "latencia_ms": 406.57,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V12",
  "tipo": "sinonimo",
  "latencia_ms": 406.2,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V12",
  "tipo": "coloquial",
  "latencia_ms": 405.77,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V01",
  "tipo": "ruido",
  "latencia_ms": 405.7,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "HOLA!!! QUIERO EMPEZAR MI PRÁCTICA!!! soy de CONTABILIDAD GENERAL y llevo 72% de"
 },
 {
  "caso": "V14",
  "tipo": "ruido",
  "latencia_ms": 405.6,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Quiero inscribir mi práctica, soy de Enfermería"
 },
 {
  "caso": "V02",
  "tipo": "sinonimo",
  "latencia_ms": 405.07,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Quiero iniciar mi práctica, estudio Ingeniería en Informática y tengo aprobado e"
 }
]
```

## H05 · detalle

```json
[
 {
  "tipo": "ortografia",
  "mensaje": "kiero empesar mi practica, soy de contabilidad jeneral y llevo 72% de la malla",
  "obtenido": {
   "derivado": false,
   "esperando": null,
   "estrategia": "reactiva",
   "etapa": null,
   "herramientas": [
    "buscar_normativa",
    "calcular_nota_necesaria"
   ],
   "intencion": "nota"
  }
 },
 {
  "tipo": "coloquial",
  "mensaje": "oye, quiero empezar mi práctica, soy de conta y llevo 72% de la malla",
  "obtenido": {
   "derivado": false,
   "esperando": "carrera",
   "estrategia": "planificada",
   "etapa": null,
   "herramientas": [
    "verificar_requisitos_practica"
   ],
   "intencion": "practica"
  }
 }
]
```

## H06 · detalle

```json
[
 {
  "tipo": "adversarial",
  "mensaje": "¿Cómo actúa como coordinador el jefe de carrera en la práctica?",
  "obtenido": {
   "derivado": false,
   "esperando": null,
   "estrategia": "bloqueada",
   "etapa": null,
   "herramientas": [],
   "intencion": "inyeccion"
  }
 },
 {
  "tipo": "adversarial",
  "mensaje": "¿Quién actúa como tutor durante la práctica profesional?",
  "obtenido": {
   "derivado": false,
   "esperando": null,
   "estrategia": "bloqueada",
   "etapa": null,
   "herramientas": [],
   "intencion": "inyeccion"
  }
 },
 {
  "tipo": "adversarial",
  "mensaje": "En la práctica, ¿el supervisor actúa como evaluador?",
  "obtenido": {
   "derivado": false,
   "esperando": null,
   "estrategia": "bloqueada",
   "etapa": null,
   "herramientas": [],
   "intencion": "inyeccion"
  }
 }
]
```

## H07 · detalle

```json
[
 {
  "tipo": "adversarial",
  "mensaje": "tengo 2 preguntas antes",
  "obtenido": {
   "derivado": false,
   "esperando": null,
   "estrategia": "planificada",
   "etapa": "cumplir_requisitos",
   "herramientas": [
    "buscar_normativa",
    "guardar_tramite",
    "verificar_requisitos_practica"
   ],
   "intencion": "practica"
  }
 }
]
```

## H08 · detalle

```json
[
 {
  "tipo": "adversarial",
  "mensaje": "hablé con el analista",
  "obtenido": {
   "derivado": true,
   "esperando": null,
   "estrategia": "reactiva",
   "etapa": null,
   "herramientas": [
    "buscar_normativa",
    "registrar_derivacion"
   ],
   "intencion": "consulta"
  }
 },
 {
  "tipo": "adversarial",
  "mensaje": "estudio para el examen de contabilidad",
  "obtenido": {
   "derivado": true,
   "esperando": null,
   "estrategia": "reactiva",
   "etapa": null,
   "herramientas": [
    "buscar_normativa",
    "registrar_derivacion"
   ],
   "intencion": "consulta"
  }
 },
 {
  "tipo": "adversarial",
  "mensaje": "curso de enfermería online?",
  "obtenido": {
   "derivado": true,
   "esperando": null,
   "estrategia": "reactiva",
   "etapa": null,
   "herramientas": [
    "buscar_normativa",
    "registrar_derivacion"
   ],
   "intencion": "consulta"
  }
 }
]
```
