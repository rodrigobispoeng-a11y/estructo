"""Testes de oráculo do CalcPunc trazidos com o motor (`estructo.puncao.calcpunc`, frente de punção, 22/11/2026): a
pasta no sys.path para os imports entre arquivos de teste (`from exemplos_calcpunc import ...`), como no
tests/conftest.py do CalcPunc. Os arquivos ganharam o prefixo `test_calcpunc_` (nomes únicos na suíte)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
