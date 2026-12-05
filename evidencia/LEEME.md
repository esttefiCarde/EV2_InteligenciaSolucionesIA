# Evidencia de pruebas

## EP3 (observabilidad)

- `analisis_logs_<corrida>.md` / `.json`: hallazgos de `scripts/analizar_logs.py` sobre cada corrida de
  `scripts/observar_agente.py` (latencia atípica, cuellos de botella, errores, inconsistencias, privacidad).
- `comparacion_<antes>_vs_<despues>.md`: precisión, consistencia, errores y latencia antes y después de las correcciones.
- `consola_evaluar_ep1_llm_retirado.txt`: salida real de `python scripts/evaluar.py` con un token configurado
  (14-11-2026). Cada llamada a GitHub Models falla con «got str: 'OK'» y el sistema usa el generador local; la latencia
  media de la evaluación sube a 823 ms (67 ms sin token). Este registro motivó la prueba de salud y el disyuntor del LLM.
- Las corridas `*_simulado` usan el RAG de prueba (reproducibles, sin red); las `*_real`, el índice ChromaDB.
- Gráficos para el informe: `docs/observabilidad/*.png` (`python scripts/graficos_observabilidad.py`).
- Pendiente en el computador del equipo: `pytest -v > evidencia/pytest_salida_ep3.txt`, las corridas `*_real` y
  capturas del dashboard (`streamlit run dashboard.py`).

## EP2 (agente)

- `pytest_salida_ep2.txt`: salida de `pytest -v` (90 pruebas: herramientas, memoria, planificador, agente con LLM
  simulado y las del EP1).
- `transcripcion_agente_simulado.md`: 15 escenarios multi-turno con RAG simulado (`python scripts/evaluar_agente.py --simulado`).
- `transcripcion_agente_real_local.md`: los mismos escenarios con el índice ChromaDB real y sin token.
- `captura_interfaz_respuesta.jpg` y `captura_interfaz_traza.jpg`: la interfaz Streamlit completando el escenario E01
  (pausa por carrera y avance de malla, reanudación, memoria en la barra lateral, plan y traza).
- La corrida con GPT-4o-mini no se pudo hacer: GitHub Models fue retirado el 30-07-2026 (ver EP3).

## EP1 (RAG)

- `pruebas_unitarias_salida.txt`: salida de las 26 pruebas del EP1.
- `python scripts/evaluar.py` genera `evaluacion/resultados_completo.json` (22 preguntas).
