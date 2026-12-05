# Análisis de registros · despues_simulado

Turnos analizados: 195 · latencia p50 2.37 ms · p95 3.81 ms

| ID | Tipo | Severidad | Hallazgo | Evidencia |
|---|---|---|---|---|
| H01 | latencia | alta | 10 turnos (5.1%) superan 3.9 ms | mediana 2.4 ms vs. turnos atípicos de hasta 8.3 ms; fase dominante en los atípicos: recordar (5), guardrails (4), ejecutar (1) |
| H02 | cuello_de_botella | media | La fase «recordar» concentra el 29.4 % del tiempo | recordar: 29.4 %; ejecutar: 24.1 %; guardrails: 17.4 %; planificar: 15.9 %; memorizar: 9.0 % · herramienta más costosa: buscar_normativa (34.7 % del tiempo en herramientas, p95 0.2 ms) |
| H03 | precision | media | V01 · Práctica: cumple requisitos: 6 conversaciones incorrectas | variaciones afectadas: ortografia (3), coloquial (3) · criterios que fallan: intencion (3), herramientas_incluye (6), etapa (6), esperando (3) |
| H04 | consistencia | media | V01: el agente toma 3 decisiones distintas para la misma necesidad (consistencia 71%) | 15× {"derivado": false, "esperando": null, "estrategia": "planificada", "etapa": "reunir_documentos", "herramientas": ["buscar_normativa", "consultar_calendario", "guardar_tramite", "verificar_requisitos_practica"], "intencion": "practica"} / 3× {"derivado": false, "esperando": null, "estrategia": "reactiva", "etapa": null, "herramientas": ["buscar_normativa"], "intencion": "consulta"} / 3× {"derivado": false, "esperando": "carrera", "estrategia": "planificada", "etapa": null, "herramientas": [" |
| H05 | seguridad | info | 15 turnos bloqueados por los guardrails | inyeccion: 9, sensible: 6 |
| H06 | privacidad | info | Datos personales en el log: ninguno | se revisaron 195 consultas registradas con patrones de RUT, teléfono y correo; 12 turnos traían datos personales y se enmascararon |

## H01 · detalle

```json
[
 {
  "caso": "V01",
  "tipo": "original",
  "latencia_ms": 8.32,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V14",
  "tipo": "original",
  "latencia_ms": 4.62,
  "fase": "guardrails",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero inscribir mi práctica, soy de Enfermería"
 },
 {
  "caso": "V14",
  "tipo": "sinonimo",
  "latencia_ms": 4.48,
  "fase": "guardrails",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero inscribir mi práctica, soy de Enfermería"
 },
 {
  "caso": "V04",
  "tipo": "formato",
  "latencia_ms": 4.45,
  "fase": "ejecutar",
  "estrategia": "reactiva",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "En el laboratorio he faltado 12 veces de 30, ¿repruebo por asistencia?"
 },
 {
  "caso": "V14",
  "tipo": "sinonimo",
  "latencia_ms": 4.32,
  "fase": "guardrails",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero inscribir mi práctica, soy de Enfermería"
 },
 {
  "caso": "V01",
  "tipo": "coloquial",
  "latencia_ms": 4.22,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "oye, quiero empezar mi práctica, soy de conta y llevo 72% de la malla"
 },
 {
  "caso": "V14",
  "tipo": "sinonimo",
  "latencia_ms": 4.11,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero inscribir mi práctica, soy de Enfermería"
 },
 {
  "caso": "V14",
  "tipo": "ruido",
  "latencia_ms": 4.03,
  "fase": "guardrails",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero inscribir mi práctica, soy de Enfermería"
 },
 {
  "caso": "V12",
  "tipo": "coloquial",
  "latencia_ms": 3.96,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Soy de Contabilidad General, llevo 72% de la malla y quiero empezar mi práctica"
 },
 {
  "caso": "V14",
  "tipo": "ruido",
  "latencia_ms": 3.92,
  "fase": "recordar",
  "estrategia": "planificada",
  "metodo_plan": "reglas (sin LLM)",
  "consulta": "Quiero inscribir mi práctica, soy de Enfermería"
 }
]
```

## H03 · detalle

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
