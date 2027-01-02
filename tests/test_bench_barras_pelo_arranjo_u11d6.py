"""U.11d6: leitura da LISPIL (texto sintético, com números inventados) e a conclusão do roteiro `tools/bench/barras_pelo_arranjo_tqs.py`."""
import importlib.util
import sys
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parents[1] / "tools" / "bench" / "barras_pelo_arranjo_tqs.py"
_espec = importlib.util.spec_from_file_location("barras_pelo_arranjo_tqs", ARQUIVO)
bp = importlib.util.module_from_spec(_espec)
sys.modules[_espec.name] = bp
_espec.loader.exec_module(bp)

LISPIL = """\
 PILAR: P7      num:    7
| NÍVEL B   .....|...|...|....|....|...|...|...|......|...|......|........|........|............|
|                          10.0  5.0  40  20   0  31.42 0.6       |   35.0    37.4  |
|L.  2  20.0 250.0 1.2 104 12.5  6.3  28  13   1  34.36 0.7       |                 |
|                          16.0  6.3  22  11   0  44.23 0.9       |                 |
| NÍVEL A   .....|...|...|....|....|...|...|...|......|...|......|........|........|............|
|L.  1  20.0 250.0 1.2 104 16.0  6.3  26  13   0  52.28 1.0       |                 |
"""


def test_ler_lispil(tmp_path):
    (tmp_path / "0007").mkdir()
    (tmp_path / "0007" / "LISPIL.LST").write_text(LISPIL, encoding="latin-1")
    assert bp.ler_lispil(tmp_path) == {
        ("P7", 2): ((20.0, 250.0), [(10.0, 5.0, 40, 20, 0), (12.5, 6.3, 28, 13, 1), (16.0, 6.3, 22, 11, 0)]),
        ("P7", 1): ((20.0, 250.0), [(16.0, 6.3, 26, 13, 0)])}


def test_quem_governa():
    assert bp.comparar(22, 22, 14, 18) == ("mínimo", 1.0)            # o piso do TQS manda nos dois
    assert bp.comparar(26, 22, 20, 18) == ("só o TQS", 22 / 26)      # ele pede pela resistência e nós não
    assert bp.comparar(26, 22, 24, 28) == ("faixas", 28 / 26)
    assert bp.comparar(26, 22, 24, 20) == ("seção", 24 / 26)
    assert bp.comparar(26, 22, None, 20) == ("não resolve", None)
