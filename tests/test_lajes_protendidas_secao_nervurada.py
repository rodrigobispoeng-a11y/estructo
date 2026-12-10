"""VI.10d5c (OBRA-4 × TQS): seção da RPU na laje nervurada e os limites do cabo (`elevacao_rpu.secao_no_corte`).

Achados na comparação do perfil gerado pelo Estructo com o do EAGLPRO nas 127 RPUs da OBRA-4 (PavPlus):
- D-1514: o TQS desce o cabo nas nervuras (pontos baixos a ~4 cm do fundo da laje toda); a capa sobre as cubetas não
  limita o cabo quando há nervura ou região cheia no corte;
- D-1513: o corte que só raspa o canto de uma cubeta (menos de 1 cm) prendia o cabo na capa numa faixa maciça.

Fôrma Impacto 10 + capa 10 do `test_lajes_protendidas_pavplus` (módulo 0,61 m; vazio médio 0,47 m, de
0,07 + 0,61·j a 0,54 + 0,61·j; nervuras de 0,14 m entre eles). Oráculo à mão em cada teste.
"""
from __future__ import annotations

import pytest

from estructo.lajes import elevacao_rpu as el
from tests.test_lajes_protendidas_pavplus import M, _pavimento


def _corte(pav, x: float, y0: float, y1: float):
    """Corte na linha x = cte (normal em x, como numa RPU na direção x), restrito à faixa y0..y1."""
    faixa = [(x - 0.3, y0), (x + 0.3, y0), (x + 0.3, y1), (x - 0.3, y1)]
    return el.secao_no_corte(pav, (x, (y0 + y1) / 2.0), (1.0, 0.0), [(faixa, 1.0, 0.0)])


def test_rpu_nervurada_o_cabo_desce_na_nervura():
    """Faixa y = 1,22..2,44 na coluna de cubetas i = 3 (x = 0,305 + 3·0,61 = 2,135), cubetas j = 1..8:
    vazios j = 2 (1,29–1,76) e j = 3 (1,90–2,37) → 0,94 m só de capa (0,10 m); nervuras 1,22–1,29, 1,76–1,90 e
    2,37–2,44 → 0,28 m com 0,20 m. A = 0,28·0,20 + 0,94·0,10 = 0,150 m²;
    cg = (0,056·(−0,10) + 0,094·(−0,05))/0,150 = −0,068667 m.
    O cabo vai até o fundo das nervuras (−0,20; antes da D-1514, a capa: −0,10)."""
    _p, _ed, pav = _pavimento(10, 10, range(1, 9))
    sc = _corte(pav, 0.305 + 3 * M, 2 * M, 4 * M)
    assert sorted((round(b, 4), h) for b, _t, h in sc.retangulos) == [(0.28, 0.2), (0.94, 0.1)]
    assert sc.area == pytest.approx(0.150, abs=1e-6) and sc.cg == pytest.approx(-0.068667, abs=1e-6)
    assert sc.fundo_cabo == pytest.approx(-0.20) and sc.topo_cabo == pytest.approx(0.0)


def test_canto_de_cubeta_raspado_nao_prende_o_cabo_na_capa():
    """Faixa maciça y = 0,10..1,905 (cubetas só em j ≥ 3): a cubeta j = 3 começa em 0,07 + 3·0,61 = 1,90 e o corte
    pega 0,005 m dela, menos que `VAZIO_MINIMO` (0,01): a seção é a maciça de 1,805 × 0,20 e o cabo usa a altura toda."""
    _p, _ed, pav = _pavimento(10, 10, range(3, 9))
    sc = _corte(pav, 0.305 + 3 * M, 0.10, 1.905)
    assert [(round(b, 4), h) for b, _t, h in sc.retangulos] == [(1.805, 0.2)] and sc.capas == ()
    assert sc.fundo_cabo == pytest.approx(-0.20)


def test_so_capa_no_corte_continua_limitando():
    """Corte todo dentro de uma cubeta (y = 1,35..1,70, vazio 1,29–1,76): só capa; o cabo fica na capa (−0,10)."""
    _p, _ed, pav = _pavimento(10, 10, range(1, 9))
    sc = _corte(pav, 0.305 + 3 * M, 1.35, 1.70)
    assert sc.capas == (0,) and sc.fundo_cabo == pytest.approx(-0.10)


def test_lajes_de_espessuras_diferentes_seguem_pela_parte_mais_fina():
    """Sem nervurada, a regra da D-1153 (item 6) fica: duas maciças de 0,20 e 0,15 no corte → fundo do cabo em −0,15."""
    sc = el.Secao([(1.0, 0.0, 0.20), (1.0, 0.0, 0.15)])
    assert sc.fundo_cabo == pytest.approx(-0.15)


# --- VI.10d5d (D-1515): altura da RPU na laje nervurada vai para a mesa ------------------------------------------
def test_altura_na_rpu_nervurada_engrossa_a_mesa_e_mantem_as_nervuras():
    from estructo.lajes.diagramas_rpu import secao_com_altura
    from estructo.lajes.elevacao_rpu import Secao
    # corte 20/10: nervura 0,28 × 0,20 e capa sobre vazio 0,94 × 0,10, topo 0
    sec = Secao([(0.28, 0.0, 0.20), (0.94, 0.0, 0.10)], (1,))
    nova = secao_com_altura(sec, 0.22, 1.22)
    # à mão: h 22 → nervura 0,28 × 0,22, mesa 0,94 × 0,12 (TQS: altura 22, mesa 12, mesmas nervuras)
    assert [v for r in nova.retangulos for v in r] == pytest.approx([0.28, 0.0, 0.22, 0.94, 0.0, 0.12])
    assert nova.capas == (1,)
    # A = 0,28·0,22 + 0,94·0,12 = 0,0616 + 0,1128 = 0,1744
    assert nova.area == pytest.approx(0.1744)
    assert nova.fundo_cabo == pytest.approx(-0.22)


def test_altura_na_rpu_macica_continua_retangular():
    from estructo.lajes.diagramas_rpu import secao_com_altura
    from estructo.lajes.elevacao_rpu import Secao
    nova = secao_com_altura(Secao([(1.0, -0.02, 0.20)]), 0.22, 1.0)
    assert [v for r in nova.retangulos for v in r] == pytest.approx([1.0, -0.02, 0.22])


def test_importacao_grava_a_altura_do_tqs_quando_difere_da_laje():
    from types import SimpleNamespace
    from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
    from estructo.tqs.importar_rpus import altura_da_rpu
    laje = SimpleNamespace(contorno=[(0, 0), (10, 0), (10, 5), (0, 5)], espessura=0.20)
    pav = SimpleNamespace(lajes=[laje])
    rpu = RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(1.0, 2.0), (9.0, 2.0)], largura=1.0)
    altura_da_rpu(rpu, SimpleNamespace(altura=22.0), pav)
    assert rpu.alturas == [(0.0, 8.0, 0.22)]
    igual = RegiaoProtensaoUniforme(nome="RPU 2", pontos=[(1.0, 2.0), (9.0, 2.0)], largura=1.0)
    altura_da_rpu(igual, SimpleNamespace(altura=20.0), pav)
    assert igual.alturas == []
