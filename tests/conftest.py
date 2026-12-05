import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest


@pytest.fixture(autouse=True)
def _llm_disponible():
    """El disyuntor del LLM es global: cada prueba parte con el LLM disponible."""
    from src.llm import ESTADO_LLM
    ESTADO_LLM.reiniciar()
    yield
    ESTADO_LLM.reiniciar()
