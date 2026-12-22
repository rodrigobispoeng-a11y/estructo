"""P.6c9c1: cargas por metro no topo do muro não integrado, por caso (`fundacoes.muros.cargas_topo`, hipótese D-381).

Muro do S.7e2 (`test_muro_isolado_s7e2`): H = 3,0, h = 0,4, t = 0,2, linha da planta na face livre (L-INT), aterro
à direita da linha; fuste com Hf = 3,0 − 0,4 = 2,6 m. Oráculos à mão:
1. Pilar P3 0,20 × 0,20 em (2,0; −0,05), nascendo no topo de M1 (0 → 4 m) e subindo 3 m: peso 25·0,04·3 = 3 kN
   (S.7e2). Espraiamento a 45° até o engaste: [2 − 2,6; 2 + 2,6] ∩ [0; 4] = o muro todo, então pico = média =
   3/4 = 0,75 kN/m. A superfície média do topo fica a t/2 = 0,10 m da linha, do lado do aterro (y = −0,10); o pilar está
   0,05 m para o lado da frente: momento 3·0,05 = 0,15 kN·m, por metro 0,0375 kN·m/m, tracionando a face do aterro
   (positivo, a convenção do motor).
2. Mesmo pilar em (0,5; −0,10) num muro de 8 m: espraiamento [−2,1; 3,1] ∩ [0; 8] = 3,1 m; pico 3/3,1 =
   0,967742 kN/m; média 3/8 = 0,375 kN/m; sem excentricidade (no eixo).
3. Laje 4 × 4 maciça h = 0,12 entre M1 e M2 (S.7e2): 24 kN em cada muro, média 24/4 = 6 kN/m no PP; o pico não é
   menor que a média.
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.muros import cargas_topo as ct
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

from tests.test_muro_isolado_s7e2 import _edificio, _muro, _pilar


def _com_pilar(x, y, L=4.0):
    ed = _edificio()
    ed.pavimentos[0].muros.append(_muro(pts=((0.0, 0.0), (L, 0.0))))
    _pilar(ed, "P3", x, y)
    return Projeto(edificios=[ed]), ed, ed.pavimentos[0].muros[0]


def test_pilar_no_meio_excentrico():
    proj, ed, m = _com_pilar(2.0, -0.05)
    c = ct.cargas_no_topo(proj, ed, m)["PP"]
    assert c.n_medio == pytest.approx(0.75, rel=1e-6)
    assert c.n_max == pytest.approx(0.75, rel=1e-6)
    assert c.m_medio == pytest.approx(0.0375, rel=1e-6)
    assert c.m_max == pytest.approx(0.0375, rel=1e-6) and c.m_min == pytest.approx(0.0375, rel=1e-6)


def test_pilar_perto_da_ponta_espraiamento_cortado():
    proj, ed, m = _com_pilar(0.5, -0.10, L=8.0)
    c = ct.cargas_no_topo(proj, ed, m)["PP"]
    assert c.n_medio == pytest.approx(3.0 / 8.0, rel=1e-6)
    assert c.n_max == pytest.approx(3.0 / 3.1, rel=1e-6)
    assert c.m_max == pytest.approx(0.0, abs=1e-9) and c.m_min == pytest.approx(0.0, abs=1e-9)


@pytest.mark.usefixtures("carga_laje_tributaria_no_teste_d2324")   # D-2324: oráculo com a carga tributária (D-59)
def test_laje_entre_dois_muros():
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo", id="SUB")])
    sub = ed.pavimentos[0]
    sub.muros += [_muro("M1"), _muro("M2", ((4.0, 4.0), (0.0, 4.0)))]
    sub.lajes.append(el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    c = ct.cargas_no_topo(proj, ed, sub.muros[0])["PP"]
    assert c.n_medio == pytest.approx(6.0, rel=1e-6)
    assert c.n_max >= c.n_medio - 1e-9


def test_sem_pecas_apoiadas_nao_ha_carga():
    ed = _edificio()
    ed.pavimentos[0].muros.append(_muro())
    proj = Projeto(edificios=[ed])
    assert ct.cargas_no_topo(proj, ed, ed.pavimentos[0].muros[0]) == {}


def test_muro_integrado_recusa():
    proj, ed, m = _com_pilar(2.0, -0.05)
    m.integrado = True
    with pytest.raises(ValueError, match="integrado"):
        ct.cargas_no_topo(proj, ed, m)


def test_distribuir_a_mao():
    """Duas forças de 2 e 4 kN em s = 1 e s = 3 num muro de 4 m, largura 2: [0; 2] e [2; 4], 1 e 2 kN/m."""
    d = ct.distribuir([(1.0, 2.0), (3.0, 4.0)], 4.0, 2.0)
    assert ct.maximo(d) == pytest.approx(2.0) and ct.minimo(d) == pytest.approx(1.0)


def _pilar_em(muro, x, y):
    ed = _edificio()
    ed.pavimentos[0].muros.append(muro)
    _pilar(ed, "P3", x, y)
    return ct.cargas_no_topo(Projeto(edificios=[ed]), ed, muro)["PP"]


def test_aterro_a_esquerda():
    """Linha (0; 0) → (4; 0) com o aterro à esquerda (+y): a superfície média do topo fica em y = +0,10. Pilar em
    y = +0,05 está 0,05 m para a frente: M = +0,0375 kN·m/m; em y = +0,15, 0,05 m para o aterro: M = −0,0375."""
    m = _muro(lado="Esquerdo")
    assert _pilar_em(m, 2.0, 0.05).m_medio == pytest.approx(0.0375, rel=1e-6)
    m = _muro(lado="Esquerdo")
    assert _pilar_em(m, 2.0, 0.15).m_medio == pytest.approx(-0.0375, rel=1e-6)


def test_l_ext_linha_na_divisa():
    """L-EXT, B = 2,0, a = 1,8, t = 0,2: a linha da planta é a divisa (x = B = 2,0 na seção), o topo vai de x = 1,8 a
    2,0 e a superfície média fica em x_c = 1,9. Aterro à direita (−y): o ponto y = +0,05 fica em x = 2,0 − 0,05 =
    1,95, 0,05 m para o lado do aterro: M = 3·(1,9 − 1,95)/4 = −0,0375 kN·m/m."""
    m = _muro()
    m.tipologia, m.ponta = "L-EXT", 1.8
    assert _pilar_em(m, 2.0, 0.05).m_medio == pytest.approx(-0.0375, rel=1e-6)
