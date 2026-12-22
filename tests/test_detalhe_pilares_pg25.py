"""PG.25 (11/12/2026): a tração nas barras de cada lance (`armacao_modelo.barras_tracionadas`) uma vez por lance no
detalhamento, guardada pelo próprio resultado e, com processos, feita em paralelo. É a mesma conta: as respostas
têm de ser as do cálculo direto (oráculo: `test_barras_tracionadas_pelo_equilibrio`, feito à mão)."""
from __future__ import annotations

from estructo.pilares import armacao_modelo as am
from tests.test_pilar_armacao_modelo import _resultado

CASOS = [[(600.0, 0.0, 0.0)], [(600.0, 3.0, 0.0)], [(0.0, 10.0, 0.0)], [(600.0, 0.0, 0.0), (0.0, 10.0, 0.0)]]
ESPERADO = [False, False, True, True]          # os do teste à mão de test_pilar_armacao_modelo


def test_conta_uma_vez_por_resultado(monkeypatch):
    feitas = []
    original = am._barras_tracionadas
    monkeypatch.setattr(am, "_barras_tracionadas", lambda r: feitas.append(r) or original(r))
    rs = [_resultado(c) for c in CASOS]
    with am.tracionadas_guardadas():
        for _ in range(3):                       # lances, arranjos e armação pedem cada lance
            assert [am.barras_tracionadas(r) for r in rs] == ESPERADO
        with am.tracionadas_guardadas():         # aninhado: vale o memo de fora
            assert [am.barras_tracionadas(r) for r in rs] == ESPERADO
    assert len(feitas) == len(rs)
    assert am._TRACAO_GUARDADA is None
    assert [am.barras_tracionadas(r) for r in rs] == ESPERADO      # fora do bloco, conta direta
    assert len(feitas) == 2 * len(rs)


def test_em_paralelo_da_o_mesmo(monkeypatch):
    rs = [_resultado(c) for c in CASOS]
    assert am.guardar_tracionadas(rs, 2, minimo_secoes=0) == 0           # sem memo ativo não faz nada
    with am.tracionadas_guardadas():
        assert am.guardar_tracionadas(rs, 1, minimo_secoes=0) == 0       # 1 processo: fica para o detalhe
        assert am.guardar_tracionadas(rs, 2) == 0                        # poucas seções: não abre processos
        assert am.guardar_tracionadas(rs, 2, minimo_secoes=0) == len(rs)
        monkeypatch.setattr(am, "_barras_tracionadas", lambda r: (_ for _ in ()).throw(AssertionError("refez")))
        assert [am.barras_tracionadas(r) for r in rs] == ESPERADO
        assert am.guardar_tracionadas(rs, 2, minimo_secoes=0) == 0       # já guardados
