"""VI.11a2 (D-2232): apoio G11 no CANTO do pilar com as duas linhas da malha correndo sobre as faces, nenhuma entrando.

Obra-padrão (`tools/obra_padrao_tqs.py`), Tipo: P8 30 × 50 em (10; 5) entre a V5 (y = 5) e a V7 (x = 10), vigas 15 cm;
a malha de 0,35 passa nas faces x = 10,15 e y = 5,25 e as duas chegam ao canto (10,15; 5,25), a da face de cima vindo
de leste e a da face direita vindo de cima. O Estructo recusava a grelha (K3-G11-SEM-REGRA: «sem uma barra entrando»)
e as plantas Transição, Tipo e Cobertura ficavam fora do placar.

Oráculo (FOR0005M.GRE do TQS V26 da obra-padrão processada do zero com os critérios de fábrica, lido à mão; o .GRE não
vai ao repositório): o nó do canto (nó 1425) não é apoio; dele saem dois trechos rígidos (material RIGID) de 0,09 m, um
para (10,06; 5,25) ao longo da face de cima e um para (10,15; 5,16) ao longo da face direita, cada um com uma mola G11
(ângulos 180° e 270°) de valores 1151 / 304,4 / 14 090 tf·m, tf·m e tf/m, os mesmos dos nós no meio das faces. Com
E = 2,684·10⁶ tf/m², L = 3,0 m (lance de baixo, lance de cima igual: Σ = 2/L), divisores 4 e 4:
- b = 0,35 (espaçamento da malha) e d = mín(corda; 1,5·0,12) = 0,18 m:
  E·b·d/L/4 = 14 090; 4·E·(d·b³/12)·Σ/4 = 1151 (giro em torno da barra); 4·E·(b·d³/12)·Σ/4 = 304,4 (flexão).
- Trecho rígido com a mola na ponta = a mola levada ao canto, K = Tᵀ·K_meio·T com w_meio = w + θx·r_y − θy·r_x (Beer e
  Johnston); as duas somam no nó do canto. Braços r = (−0,09; 0) e (0; −0,09):
  UZ,UZ = 2·kz; RX,RX = RY,RY = kt + kn + kz·0,09²; UZ,RX = kz·r_y = −0,09·kz; UZ,RY = −kz·r_x = +0,09·kz; RX,RY = 0.
Os coeficientes do Estructo saem sem o E (o material entra no solver); comparo divididos por E.
"""
from __future__ import annotations

import pytest

from estructo.analitico import grelha as gr
from estructo.modelo import Criterio
from tools.obra_padrao_tqs import projeto_padrao

E_TQS = 2.684e6                     # tf/m², MATERIAIS do .GRE
KZ, KT, KN = 14090.0, 1151.0, 304.4  # tf/m, tf·m, tf·m (RESTRICOES do .GRE, nós 1468 e 1469)
R = 0.09                            # m, trechos rígidos 3422 e 3562 do .GRE


@pytest.fixture(scope="module")
def tipo():
    proj = projeto_padrao()
    ed = proj.edificios[0]
    # D-1085: b do G11 = espaçamento da malha (critério que a rodada da obra-padrão liga, como o TQS)
    proj.criterios.append(Criterio("grelha_largura_faixa_malha", 1.0, "edifício", ed.id))
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    return ed, gr.gerar(proj, ed, pav.id)


def test_grelha_do_tipo_sem_g11_recusado(tipo):
    _ed, s = tipo
    assert not [d for d in s.diagnosticos if d.codigo == "K3-G11-SEM-REGRA"]


def test_canto_do_p8_soma_as_duas_molas_do_tqs(tipo):
    ed, s = tipo
    p8 = next(p for p in ed.pilares if p.nome == "P8")
    nos = {n.id: n for n in s.nos}
    canto = [v for v in s.vinculos if v.origem and v.origem[0].elemento_id == p8.id and v.mola_regra is not None
             and (round(nos[v.no].x, 3), round(nos[v.no].y, 3)) == (10.15, 5.25)]
    assert len(canto) == 1
    k = {(a, b): kk for a, b, kk in canto[0].mola_regra.coeficientes}
    kz, kt, kn = KZ / E_TQS, KT / E_TQS, KN / E_TQS
    rel = 2e-3                                   # 4 algarismos do .GRE
    assert k[("UZ", "UZ")] == pytest.approx(2 * kz, rel=rel)
    assert k[("RX", "RX")] == pytest.approx(kt + kn + kz * R * R, rel=rel)
    assert k[("RY", "RY")] == pytest.approx(kt + kn + kz * R * R, rel=rel)
    assert k[("UZ", "RX")] == pytest.approx(-R * kz, rel=rel)
    assert k[("UZ", "RY")] == pytest.approx(R * kz, rel=rel)
    assert abs(k.get(("RX", "RY"), 0.0)) <= 1e-12


def test_no_modelo_vi_cada_linha_do_canto_tem_a_sua_ligacao(tipo):
    """D-3875 (FOR0006MSE.GRE da Tampa do EST-OP-ESCADA, TQS V26: do canto 127 saem os RIGID 5 e 193, e deles as ligações 444 e 446 ao nó do pilar). No P8:
    nós do meio em (10,06; 5,25) e (10,15; 5,16), e a torção de cada ligação é a de uma mola, 0,10 · 2,4 · k_n (× Eci do pilar / E da laje, D-2628).
    Antes as duas viravam uma ligação só, na diagonal do canto."""
    from estructo.analitico import modelo_vi
    ed, s = tipo
    p8 = next(p for p in ed.pilares if p.nome == "P8")
    v = next(v for v in s.vinculos if v.origem and v.origem[0].elemento_id == p8.id and v.mola_regra is not None and len(v.mola_regra.medidas_g11) == 2)
    face = next(n for n in s.nos if n.id == v.no)
    soma: dict = {}
    for medida in v.mola_regra.medidas_g11:
        for a, b, k in modelo_vi.coeficientes_g11(*medida):
            soma[(a, b)] = soma.get((a, b), 0.0) + k
    for (a, b, k) in v.mola_regra.coeficientes:
        assert soma[(a, b)] == pytest.approx(k, rel=1e-9, abs=1e-15)
    m = modelo_vi._Montagem(s, 1.0)
    centro = m.no_novo(_no(face, 10.0, 5.0), "p8")
    novas = len(m.novas)
    assert m.ligacao_g11(centro, face.id, v, ("Tipo", 1, 0))
    ligadas = [b for b in m.novas[novas:] if b.tipo == "portico"]
    assert sorted(tuple(round(c, 3) for c in m.xyz(b.no_i)[:2]) for b in ligadas) == [(10.06, 5.25), (10.15, 5.16)]
    for b in ligadas:
        assert m.secoes[b.secao_id].j == pytest.approx(0.10 * 2.4 * KN / E_TQS, rel=2e-3)


def _no(modelo, x, y):
    from dataclasses import replace
    return replace(modelo, id="centro_p8", x=x, y=y)
