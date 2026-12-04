"""Os testes do árbitro (retirado do produto) importam o pacote ``arbitro_llm`` e os scripts de ``experiments/medicao`` e ``tools``: rode-os da raiz com
``python -m pytest experiments/arbitro_llm`` (o ``pytest`` da raiz não os coleta: ``testpaths`` é só ``tests``)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for pasta in (ROOT / "tools", ROOT / "experiments" / "medicao", ROOT / "experiments"):
    if str(pasta) not in sys.path:
        sys.path.insert(0, str(pasta))
