# Comparación antes_simulado_falla_llm → despues_simulado_falla_llm

| Métrica | antes_simulado_falla_llm | despues_simulado_falla_llm |
|---|---|---|
| Precisión | 82.0% | 96.0% |
| Consistencia | 94.8% | 98.1% |
| Turnos con error | 38.5% | 0.5% |
| Errores de herramientas | 0.0% | 0.0% |
| Errores del LLM | 75 | 1 |
| Falsos positivos del guardrail | 9 | 0 |
| Latencia por turno p50 (ms) | 3.06 | 2.64 |
| Latencia por turno p95 (ms) | 405.03 | 4.34 |
| Latencia por turno max (ms) | 418.43 | 409.54 |
| Duración total (s) | 33.54 | 3.51 |
| CPU por turno, media (ms) | 2.83 | 2.59 |
