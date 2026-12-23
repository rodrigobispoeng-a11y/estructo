"""P.12e6: molas dos blocos sobre estacas na base do pórtico, pela sondagem mais próxima.

Estacas hélice ø40 C30, a sondagem da calculadora de molas (P.12e4), cabeça a 1,5 m e ponta a 10 m da boca (L = 8,5 m).
Oráculo à mão com a ponta presa: Ecs = (0,8 + 0,2·30/80)·5600·√30 = 26 838 MPa, A = 0,12566 m², k = E·A/L = 396 780 kN/m
por estaca (o mesmo do `test_molas_fundacao_p12e4`). O nó do apoio fica no topo do bloco, 0,60 m acima das cabeças: com H no
nó, a cabeça recebe H e M = H·h, e o nó anda u + θ·h: F = Fuu + 2·h·|Fuθ| + h²·Fθθ."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes import molas as fm
from estructo.fundacoes.blocos.contrato import Estaca
from estructo.fundacoes.estacas import calculadora as ce
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.sondagens import CamadaSolo, Sondagem
from tests.test_portico_bloco_no_unico_d1964 import _pilar

K = 26_838e3 * math.pi * 0.16 / 4.0 / 8.5
D = fm.DadosMolas()
QUATRO = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
GRAUS = {"UX", "UY", "UZ", "RX", "RY"}


def _edificio(pos, modelo=2, angulo=0.0, excentricidade=0.0, sondagem=True, dois=False, estacas=None, **bloco):
    ed = Edificio("P12e6", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    pilares = [_pilar(ed, "P1", 0.0, fund)] + ([_pilar(ed, "P2", 2.0, fund)] if dois else [])
    estacas = estacas or [Estaca(f"E{i}", x, y, 0.40, comprimento=8.5) for i, (x, y) in enumerate(pos)]
    fund.blocos.append(el.BlocoEstacas("B1", origem=((1.0 if dois else excentricidade), 0.0), angulo=angulo, altura=0.60,
                                       contorno=[(-1.4, -1.0), (1.4, -1.0), (1.4, 1.0), (-1.4, 1.0)], estacas=estacas,
                                       pilares=[p.id for p in pilares], **bloco))
    if dois:
        ed.pavimentos[1].vigas.append(el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (2.0, 0.0)]))
    if sondagem:
        fund.sondagens.append(Sondagem("SP-01", x=3.0, y=4.0, cota_boca=0.90, nspt=list(D.spt), camadas=[
            CamadaSolo(c.topo, c.base, c.solo, c.solo) for c in D.camadas]))
    return ed, pilares, Projeto(edificios=[ed], criterios=[Criterio("portico_molas_dos_blocos", float(modelo), "edifício",
                                                                    ed.id)])


def _vinculo(*a, **k):
    ed, _p, projeto = _edificio(*a, **k)
    s = portico.gerar(projeto, ed)
    (v,) = s.vinculos
    return s, v, dict(v.molas)


def _avisos(s):
    return [d.mensagem for d in s.diagnosticos if d.codigo == "P12E6-MOLAS"]


def _cabeca():
    return fm.grupo_de_estacas(ce.DadosEstacaIsolada(ponta=10.0, topo=1.5, camadas=D.camadas, spt=D.spt), [(0.0, 0.0)]).cabeca


def test_quatro_estacas_a_mao_e_recalque_no_solver():
    s, v, m = _vinculo(QUATRO)
    assert v.restricoes[:5] == (False,) * 5
    assert m["UZ"] == pytest.approx(4 * K, rel=1e-3)
    # H no topo do bloco: quatro cabeças em paralelo mais o giro do grupo, Σk·x² = 4·K·0,25 = K
    h, c = 0.60, 4 * _cabeca() + np.array([[0.0, 0.0], [0.0, K]])
    f = np.linalg.inv(c)
    assert 1 / m["UX"] == pytest.approx(f[0, 0] + 2 * h * abs(f[0, 1]) + h * h * f[1, 1], rel=1e-3)
    assert m["UY"] == pytest.approx(m["UX"]) and m["RX"] == pytest.approx(m["RY"])
    assert m["RX"] == pytest.approx(1 / f[1, 1], rel=1e-3)                  # o giro não depende da altura do nó
    assert "SP-01, a 5,0 m" in _avisos(s)[0]
    topo = next(n for n in s.nos if abs(n.z - 3.0) < 1e-9)
    s = replace(s, cargas_nodais=(ct.CargaNodal("C", "V", topo.id, (0.0, 0.0, -1000.0), (0.0, 0.0, 0.0), ()),),
                casos=(ct.CasoAnalise("V", "ELS"),))
    r = ss.resolver_snapshot(s, "V")
    assert r.deslocamentos[v.no][2] == pytest.approx(-1000.0 / (4 * K), rel=1e-3)


def test_estaca_unica_no_topo_do_bloco():
    _s, _v, m = _vinculo([(0.0, 0.0)])
    f, h = np.linalg.inv(_cabeca()), 0.60
    assert 1 / m["UX"] == pytest.approx(f[0, 0] + 2 * h * abs(f[0, 1]) + h * h * f[1, 1], rel=1e-6)


def test_bloco_girado_troca_os_eixos():
    _s, _v, reto = _vinculo([(-0.5, 0.0), (0.5, 0.0)])
    _s, _v, girado = _vinculo([(-0.5, 0.0), (0.5, 0.0)], angulo=math.pi / 2)
    assert reto["RY"] > 5 * reto["RX"]                          # as duas ao longo de x prendem o giro em torno de y
    assert (girado["RX"], girado["RY"]) == pytest.approx((reto["RY"], reto["RX"]))
    assert (girado["UX"], girado["UY"]) == pytest.approx((reto["UY"], reto["UX"]))


def test_pilar_excentrico_desce_com_o_giro_do_bloco():
    """Pilar a 0,30 m do centro de duas estacas ao longo de x: F = 1/(2K) + 0,30²/Kry, Kry no centro com o resto livre."""
    _s, _v, centrado = _vinculo([(-0.5, 0.0), (0.5, 0.0)])
    _s, _v, m = _vinculo([(-0.5, 0.0), (0.5, 0.0)], excentricidade=0.30)
    assert 1 / m["UZ"] == pytest.approx(1 / (2 * K) + 0.09 / centrado["RY"], rel=1e-3)


def test_energia_igual_em_qualquer_ponto_do_corpo_rigido():
    """uᵀKu não muda com o ponto nem com os eixos; u_C = u_P + θ × d pelo produto vetorial."""
    rng = np.random.default_rng(1)
    a = rng.normal(size=(5, 5))
    k, ang, d = a @ a.T, 0.7, (0.4, -0.3, -0.6)
    u = rng.normal(size=5)
    uc = u[:3] + np.cross([u[3], u[4], 0.0], d)
    c, s = math.cos(ang), math.sin(ang)
    local = np.array([c * uc[0] + s * uc[1], -s * uc[0] + c * uc[1], uc[2], c * u[3] + s * u[4], -s * u[3] + c * u[4]])
    assert u @ mbl.no_ponto(k, ang, d) @ u == pytest.approx(local @ k @ local)


def test_meio_elastico_como_a_calculadora():
    """A mola vertical não depende da altura do nó: a mesma da calculadora com quatro estacas a 1 m."""
    _s, _v, m = _vinculo(QUATRO, modelo=1)
    calc = fm.calcular(replace(D, tipo=fm.BLOCO, n_estacas=4)).molas[0]
    assert m["UZ"] == pytest.approx(calc.kz) and m["RX"] == pytest.approx(calc.kr_x) and m["UX"] < calc.kh_x


def test_dois_pilares_ficam_no_apoio_unico():
    s, v, m = _vinculo(QUATRO, dois=True)
    assert len(v.origem) == 2 and m["UZ"] == pytest.approx(4 * K, rel=1e-3)
    _s, _v, m = _vinculo(QUATRO, dois=True, mola_vertical=1234.0)
    assert m["UZ"] == 1234.0 and GRAUS <= set(m)


@pytest.mark.parametrize("dados, trecho", [
    ({"modelo": 0}, None), ({"sondagem": False}, "sem sondagem"),
    ({"estacas": [Estaca("E1", 0.0, 0.0, 0.4, inclinacao=10.0, comprimento=8.5)]}, "inclinadas"),
    ({"estacas": [Estaca("E1", -0.5, 0.0, 0.4, comprimento=8.5), Estaca("E2", 0.5, 0.0, 0.3, comprimento=8.5)]}, "diferentes"),
    ({"estacas": [Estaca("E1", 0.0, 0.0, 0.4, comprimento=20.0)]}, "chegar à ponta")])
def test_sem_molas_fica_a_base_dos_criterios(dados, trecho):
    s, v, m = _vinculo(QUATRO, **dados)
    assert v.restricoes == (False, False, True, True, True, False) and set(m) == {"UX", "UY", "RZ"}
    assert _avisos(s) == [] if trecho is None else trecho in _avisos(s)[0]


def test_o_que_o_engenheiro_informou_no_pilar_nao_muda():
    ed, (p,), projeto = _edificio(QUATRO)
    p.mola_base_horizontal, p.base_articulada_portico = 777.0, True
    (v,) = portico.gerar(projeto, ed).vinculos
    m = dict(v.molas)
    assert m["UX"] == m["UY"] == 777.0 and "RX" not in m and not v.restricoes[3] and m["UZ"] == pytest.approx(4 * K, rel=1e-3)


def test_cotas_do_bloco_comprimento_do_criterio_e_sondagem_curta():
    """Desnível 0,20 e embutimento 0,05: a cabeça fica a −0,75 m, 1,65 m da boca. Ponta a 14,65 m com o critério de 13 m, e
    o SPT acaba a 15 m, antes dos 14,65 + 5·0,40 = 16,65 m."""
    estaca = [Estaca("E1", 0.0, 0.0, 0.40)]
    ed, _p, projeto = _edificio([], modelo=1, estacas=estaca, desnivel_topo=0.20, embutimento=0.05)
    projeto.criterios.append(Criterio("estacas_comprimento", 13.0, "edifício", ed.id))
    r = mbl.rigidez(projeto, ed, ed.pavimentos[0], ed.pavimentos[0].blocos[0], 1)
    esperado = fm.calcular(replace(D, tipo=fm.BLOCO, n_estacas=1, cota_apoio=1.65, ponta=14.65)).molas[0]
    assert r.z == pytest.approx(-0.75) and fm.molas_da_rigidez("", r.k).kz == pytest.approx(esperado.kz)
    assert "13,0 m" in r.avisos[0] and "16,65 m" in r.avisos[1]


def test_rigidez_axial_informada_vence_a_ponta_presa():
    """1e5 kN/m por estaca: 4e5 no bloco de quatro."""
    _s, _v, m = _vinculo([], estacas=[Estaca(f"E{i}", x, y, 0.40, comprimento=8.5, rigidez_axial=1e5)
                                      for i, (x, y) in enumerate(QUATRO)])
    assert m["UZ"] == pytest.approx(4e5)
