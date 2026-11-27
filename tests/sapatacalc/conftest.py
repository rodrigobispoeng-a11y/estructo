"""Testes do motor do SapataCalc trazido para o Estructo (Q.9g4): a pasta no sys.path para os imports entre arquivos
de teste (`from test_correlacoes import ...`), como no tests/conftest.py do SapataCalc."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
