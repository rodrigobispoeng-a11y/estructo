"""IU.F48 (11/12/2026): `recortar_solido` com `memo` faz cada cortador uma vez por passada e recorta igual.
Oráculo à mão: duas vigas 4 × 0,2 × 0,5 (0,4 m³ cada) entram 1 m na mesma caixa: fica 3 × 0,2 × 0,5 = 0,3 m³ cada."""
import pytest

from estructo.geometria import recorte_malha
from estructo.geometria.solidos import Prisma


def _caixa(ident, x0, y0, x1, y1, z0, z1, tipo="VigaAlavanca"):
    return Prisma(ident, ident, tipo, "pav", 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), (), z0, z1)


def test_memo_faz_o_cortador_uma_vez_e_recorta_igual(monkeypatch):
    bloco = _caixa("b", 3, -1, 5, 1, -0.2, 0.5, tipo="Sapata")
    v1 = _caixa("v1", 0, -0.1, 4, 0.1, 0, 0.5)
    v2 = _caixa("v2", 0, 0.3, 4, 0.5, 0, 0.5)
    sem = [recorte_malha.recortar_solido(v, [bloco]) for v in (v1, v2)]

    feitos = []
    original = recorte_malha.cortador_de
    monkeypatch.setattr(recorte_malha, "cortador_de", lambda q: feitos.append(q.id) or original(q))
    memo: dict = {}
    com = [recorte_malha.recortar_solido(v, [bloco], memo) for v in (v1, v2)]

    assert feitos == ["b"]                                      # o cortador do bloco foi feito uma vez só
    for a, b in zip(sem, com):
        assert b.volume == pytest.approx(0.3, abs=1e-6)
        assert a == b                                           # mesmo sólido, bit a bit


def test_memo_nao_confunde_objetos_diferentes(monkeypatch):
    # o memo é por id(); um objeto novo no mesmo id (o antigo foi apagado) não pode herdar o cortador antigo
    memo: dict = {}
    v = _caixa("v", 0, -0.1, 4, 0.1, 0, 0.5)
    outro = _caixa("b", 3, -1, 5, 1, -0.2, 0.5, tipo="Sapata")
    memo[id(outro)] = (object(), None)                          # entrada de um objeto que já não existe
    r = recorte_malha.recortar_solido(v, [outro], memo)
    assert r.volume == pytest.approx(0.3, abs=1e-6)
