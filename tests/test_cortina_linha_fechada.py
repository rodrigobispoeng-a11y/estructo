"""Cortina com a linha fechada (contorno do subsolo), com ponto repetido e com camada de areia fofa: antes saíam sem cálculo."""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.geometria import cortina_3d as c3
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import cortinas as ct
from estructo.modelo.sondagens import CamadaSolo, Sondagem

ANEL = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0), (0.0, 0.0)]


def _caso(pontos, furo=None, **k):
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    d = dict(nome="CE1", id="CE1", pontos=pontos, tipologia="Justaposta", diametro=0.60, espacamento=0.62,
             altura_escavacao=3.0, gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0, delta=math.radians(20.0),
             sobrecarga=10.0, metodo="Rankine", integrado=False)
    d.update(k)
    c = ct.CortinaEstacas(**d)
    ed.pavimentos[0].cortinas.append(c)
    if furo is not None:
        ed.pavimentos[0].sondagens.append(furo)
    return ed, c


def test_linha_fechada_calcula_os_quatro_lados():
    ed, c = _caso(ANEL)
    r = dc.dimensionar_cortina(ed, c)
    assert r.erro is None, r.erro
    assert [t.comprimento for t in r.trechos] == pytest.approx([6.0, 4.0, 6.0, 4.0])
    # cada lado é uma cortina em balanço por metro: a mesma ficha e o mesmo Md do lado lançado sozinho
    ed1, c1 = _caso(ANEL[:2])
    so = dc.dimensionar_cortina(ed1, c1).trechos[0]
    assert (r.trechos[0].ficha, r.trechos[0].Md) == pytest.approx((so.ficha, so.Md), rel=1e-9)


def test_linha_fechada_conta_a_estaca_do_fechamento_uma_vez():
    ed, c = _caso(ANEL)
    # vãos: 6/0,62 = 9,7 → 10 e 4/0,62 = 6,5 → 7; no anel há uma estaca por vão: 2 × (10 + 7) = 34
    est = ct.estacas_em_planta(c)
    assert len(est) == 34
    assert len({(round(e["x"], 6), round(e["y"], 6)) for e in est}) == 34
    assert len(c3.pontas_das_estacas(ed, c, 0.0, -4.0)) == 34
    c.pontos = ANEL[:4]                                     # aberta em U: 10 + 7 + 10 vãos, 28 estacas
    assert len(ct.estacas_em_planta(c)) == 28


def test_ponto_repetido_nao_impede_o_calculo():
    ed, c = _caso([(0.0, 0.0), (6.0, 0.0), (6.0, 0.0), (6.0, 4.0)])
    r = dc.dimensionar_cortina(ed, c)
    assert r.erro is None, r.erro
    assert [t.comprimento for t in r.trechos] == pytest.approx([6.0, 4.0])


def _furo(n):
    return Sondagem(nome="SP-01", id="SP-01", x=0.0, y=0.0, nspt=[(z, n if z <= 3 else 20) for z in range(1, 16)],
                    camadas=[CamadaSolo(0.0, 3.0, "AREIA", "Areia"), CamadaSolo(3.0, 15.0, "AREIA", "Areia")], seco=True)


def test_areia_fofa_com_phi_menor_que_o_delta():
    # φ' = √(20·3) + 15 = 22,7° (Teixeira, 1996), abaixo do δ de 23,3° do empuxo
    ed, c = _caso(ANEL[:2], _furo(3), phi=math.radians(35.0), delta=math.radians(23.3))
    r = dc.dimensionar_cortina(ed, c)
    assert r.erro is None, r.erro
    assert r.projeto_app["segments"][0]["soil"]["delta"] == pytest.approx(22.7)
    assert any("δ reduzido a 22,7°" in a for a in r.avisos)
    # no Rankine o δ só entra no passivo, por mín(δ, φ'/3) = 35/3 = 11,7° na camada de baixo: igual a qualquer δ acima disso
    c.delta = math.radians(12.0)
    s = dc.dimensionar_cortina(ed, c)
    assert (r.trechos[0].ficha, r.trechos[0].Md) == pytest.approx((s.trechos[0].ficha, s.trechos[0].Md), rel=1e-9)
    assert not any("δ reduzido" in a for a in s.avisos)
