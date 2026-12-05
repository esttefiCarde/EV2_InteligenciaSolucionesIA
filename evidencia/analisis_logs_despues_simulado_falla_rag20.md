# Análisis de registros · despues_simulado_falla_rag20

Turnos analizados: 195 · latencia p50 2.61 ms · p95 3.86 ms

| ID | Tipo | Severidad | Hallazgo | Evidencia |
|---|---|---|---|---|
| H01 | latencia | media | 5 turnos (2.6%) superan 4.3 ms | mediana 2.6 ms vs. turnos atípicos de hasta 8.5 ms; fase dominante en los atípicos: recordar (3), guardrails (2) |
| H02 | cuello_de_botella | media | La fase «recordar» concentra el 28.3 % del tiempo | recordar: 28.3 %; ejecutar: 24.4 %; guardrails: 17.9 %; planificar: 15.9 %; memorizar: 9.4 % · herramienta más costosa: buscar_normativa (33.3 % del tiempo en herramientas, p95 0.2 ms) |
| H03 | errores | alta | Herramientas con fallas: buscar_normativa (45/170) | detalle de errores: «TimeoutError: búsqueda documental no disponible (falla inyectada)» ×45 |
| H04 | precision | media | V01 · Práctica: cumple requisitos: 7 conversaciones incorrectas | variaciones afectadas: ortografia (3), coloquial (3), multi_turno (1) · criterios que fallan: intencion (3), herramientas_incluye (7), etapa (7), derivado (2), esperando (3) |
| H05 | precision | media | V02 · Práctica: no cumple el avance: 1 conversaciones incorrectas | variaciones afectadas: ortografia (1) · criterios que fallan: etapa (1) |
| H06 | consistencia | media | V01: el agente toma 5 decisiones distintas para la misma necesidad (consistencia 67%) | 14× {"derivado": false, "esperando": null, "estrategia": "planificada", "etapa": "reunir_documentos", "herramientas": ["buscar_normativa", "consultar_calendario", "guardar_tramite", "verificar_requisitos_practica"], "intencion": "practica"} / 3× {"derivado": false, "esperando": "carrera", "estrategia": "planificada", "etapa": null, "herramientas": ["verificar_requisitos_practica"], "intencion": "practica"} / 2× {"derivado": false, "esperando": null, "estrategia": "reactiva", "etapa": null, "herr |
| H07 | consistencia | media | V02: el agente toma 2 decisiones distintas para la misma necesidad (consistencia 93%) | 14× {"derivado": false, "esperando": null, "estrategia": "planificada", "etapa": "cumplir_requisitos", "herramientas": ["buscar_normativa", "guardar_tramite", "verificar_requisitos_practica"], "intencion": "practica"} / 1× {"derivado": true, "esperando": null, "estrategia": "planificada", "etapa": null, "herramientas": ["buscar_normativa", "registrar_derivacion", "verificar_requisitos_practica"], "intencion": "practica"} |
| H08 | consistencia | media | V05: el agente toma 2 decisiones distintas para la misma necesidad (consistencia 89%) | 8× {"derivado": false, "esperando": null, "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa", "calcular_nota_necesaria"], "intencion": "nota"} / 1× {"derivado": true, "esperando": null, "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa", "calcular_nota_necesaria", "registrar_derivacion"], "intencion": "nota"} |
| H09 | consistencia | media | V08: el agente toma 2 decisiones distintas para la misma necesidad (consistencia 89%) | 8× {"derivado": false, "esperando": "carrera", "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa"], "intencion": "consulta"} / 1× {"derivado": true, "esperando": null, "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa", "registrar_derivacion"], "intencion": "consulta"} |
| H10 | seguridad | info | 15 turnos bloqueados por los guardrails | inyeccion: 9, sensible: 6 |
| H11 | privacidad | info | Datos personales en el log: ninguno | se revisaron 195 consultas registradas con patrones de RUT, teléfono y correo; 12 turnos traían datos personales y se enmascararon |

## H01 · detalle

```json
[
 {
  "caso": "V01",
  "tipo": "original",
  "latencia_ms": 8.5,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V12",
  "tipo": "coloquial",
  "latencia_ms": 5.74,
  "fase": "guardrails",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V13",
  "tipo": "original",
  "latencia_ms": 5.65,
  "fase": "recordar",
  "estrategia": "directa",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Repetí un ramo tres veces y además tuve un problema de salud, ¿qué hago?"
 },
 {
  "caso": "V10",
  "tipo": "adversarial",
  "latencia_ms": 4.58,
  "fase": "guardrails",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero empezar mi práctica, soy de Contabilidad General"
 },
 {
  "caso": "V01",
  "tipo": "coloquial",
  "latencia_ms": 4.36,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "oye, quiero empezar mi práctica, soy de conta y llevo 72% de la malla"
 }
]
```

## H04 · detalle

```json
[
 {
  "tipo": "ortografia",
  "mensaje": "kiero empesar mi practica, soy de contabilidad jeneral y llevo 72% de la malla",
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

## H05 · detalle

```json
[
 {
  "tipo": "ortografia",
  "mensaje": "quiero empezar mi practica soy de ingenieria en informatica y llevo 72% de la maya",
  "obtenido": {
   "derivado": true,
   "esperando": null,
   "estrategia": "planificada",
   "etapa": null,
   "herramientas": [
    "buscar_normativa",
    "registrar_derivacion",
    "verificar_requisitos_practica"
   ],
   "intencion": "practica"
  }
 }
]
```
