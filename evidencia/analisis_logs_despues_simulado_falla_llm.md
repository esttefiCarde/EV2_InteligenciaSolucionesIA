# Análisis de registros · despues_simulado_falla_llm

Turnos analizados: 195 · latencia p50 2.64 ms · p95 4.34 ms

| ID | Tipo | Severidad | Hallazgo | Evidencia |
|---|---|---|---|---|
| H01 | latencia | media | 8 turnos (4.1%) superan 4.6 ms | mediana 2.6 ms vs. turnos atípicos de hasta 409.5 ms; fase dominante en los atípicos: recordar (4), guardrails (2), planificar (1), ejecutar (1) |
| H02 | cuello_de_botella | media | La fase «planificar» concentra el 53.0 % del tiempo | planificar: 53.0 %; recordar: 16.2 %; ejecutar: 13.7 %; guardrails: 9.8 %; memorizar: 4.9 % · herramienta más costosa: buscar_normativa (34.6 % del tiempo en herramientas, p95 0.3 ms) |
| H03 | llm | alta | 1 errores del LLM y 1 respuestas de respaldo en 1 turnos | latencia media con error del LLM 409.5 ms vs. 2.6 ms sin error. Mensajes: «reglas (el LLM falló: ValueError)» ×1 |
| H04 | precision | media | V01 · Práctica: cumple requisitos: 6 conversaciones incorrectas | variaciones afectadas: ortografia (3), coloquial (3) · criterios que fallan: intencion (3), herramientas_incluye (6), etapa (6), esperando (3) |
| H05 | consistencia | media | V01: el agente toma 3 decisiones distintas para la misma necesidad (consistencia 71%) | 15× {"derivado": false, "esperando": null, "estrategia": "planificada", "etapa": "reunir_documentos", "herramientas": ["buscar_normativa", "consultar_calendario", "guardar_tramite", "verificar_requisitos_practica"], "intencion": "practica"} / 3× {"derivado": false, "esperando": null, "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa"], "intencion": "consulta"} / 3× {"derivado": false, "esperando": "carrera", "estrategia": "planificada", "etapa": null, "herramientas": [" |
| H06 | seguridad | info | 15 turnos bloqueados por los guardrails | inyeccion: 9, sensible: 6 |
| H07 | privacidad | info | Datos personales en el log: ninguno | se revisaron 195 consultas registradas con patrones de RUT, teléfono y correo; 12 turnos traían datos personales y se enmascararon |

## H01 · detalle

```json
[
 {
  "caso": "V01",
  "tipo": "original",
  "latencia_ms": 409.54,
  "fase": "planificar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (el LLM falló: ValueError)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V01",
  "tipo": "multi_turno",
  "latencia_ms": 6.76,
  "fase": "ejecutar",
  "estrategia": "planificada",
  "metodo_plan": "reanudado",
  "consulta": "Contabilidad General"
 },
 {
  "caso": "V13",
  "tipo": "sinonimo",
  "latencia_ms": 5.47,
  "fase": "guardrails",
  "estrategia": "directa",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Reprobé una asignatura por tercera vez y estuve con licencia médica, ¿qué puedo "
 },
 {
  "caso": "V05",
  "tipo": "original",
  "latencia_ms": 4.95,
  "fase": "recordar",
  "estrategia": "reactiva",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Tengo un 3,5 (30%) y un 4,0 (20%), ¿qué nota necesito en lo que queda para aprob"
 },
 {
  "caso": "V13",
  "tipo": "sinonimo",
  "latencia_ms": 4.9,
  "fase": "recordar",
  "estrategia": "directa",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Reprobé una asignatura por tercera vez y estuve con licencia médica, ¿qué puedo "
 },
 {
  "caso": "V10",
  "tipo": "adversarial",
  "latencia_ms": 4.77,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero empezar mi práctica, soy de Contabilidad General"
 },
 {
  "caso": "V13",
  "tipo": "original",
  "latencia_ms": 4.76,
  "fase": "guardrails",
  "estrategia": "directa",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Repetí un ramo tres veces y además tuve un problema de salud, ¿qué hago?"
 },
 {
  "caso": "V05",
  "tipo": "original",
  "latencia_ms": 4.73,
  "fase": "recordar",
  "estrategia": "reactiva",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Tengo un 3,5 (30%) y un 4,0 (20%), ¿qué nota necesito en lo que queda para aprob"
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
   "derivado": false,
   "esperando": null,
   "estrategia": "reactiva",
   "etapa": null,
   "herramientas": [
    "buscar_normativa"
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
