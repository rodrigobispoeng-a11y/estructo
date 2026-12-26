"""BR.4 (D-1406): o rebaixo da base da estaca broca volta ao TQS como «DFS» do pilar (`ColumnDetailing.baseRecess`).

Modelo do `test_estaca_broca` (OBRA-3 R02 em miniatura): P904/P905 «C 25 … DFS 100» no topo da fundação. Oráculo: o
LDF do TQS traz «DFS 100» (cm) na planta em que a broca nasce; a importação guarda `rebaixo_base` = 1,00 m (D-1402) e a
ida devolve os mesmos 100 cm. Pilar comum não leva «dfs» (o DFS da fundação vai pela fundação, PB.8).
"""
import copy
import sys
from pathlib import Path
from types import SimpleNamespace

from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida

from tests.test_estaca_broca import _importar

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402


def test_ida_leva_o_dfs_da_broca_e_o_plano_grava():
    e, _ = _importar()
    pils = {p["nome"]: p for p in ida.pacote(e)["pilares"]}
    assert pils["P904"]["dfs"] == 100.0 and pils["P904"]["broca"] is True
    assert pils["P905"]["dfs"] == 100.0
    assert "dfs" not in pils["P1"] and "broca" not in pils["P1"]
    ops, _ = mt.plano(ida.pacote(e))
    assert ("pilar_base", "P904", 100.0) in ops and ("pilar_base", "P905", 100.0) in ops
    assert not any(op[0] == "pilar_base" and op[1] == "P1" for op in ops)


def test_montador_grava_o_base_recess():
    det = SimpleNamespace(baseRecess=0.0)
    m = mt.Montador.__new__(mt.Montador)
    m.log = lambda *_: None
    m._pilar_base(SimpleNamespace(columnDetailing=det), ("pilar_base", "P904", 100.0))
    assert det.baseRecess == 100.0


def test_volta_traz_o_dfs_mudado_no_tqs():
    e, _ = _importar()
    base = ida.pacote(e)
    assert ao.planejar(e, base, copy.deepcopy(base), e).vazia
    tqs = copy.deepcopy(base)
    next(p for p in tqs["pilares"] if p["nome"] == "P904")["dfs"] = 130.0
    at = ao.planejar(e, base, tqs, e)
    depois = {getattr(x.depois, "nome", ""): x.depois for x in at.diferenca.alterados}
    assert abs(depois["P904"].rebaixo_base - 1.30) < 1e-9
