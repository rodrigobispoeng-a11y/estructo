"""D-798, fatia T.4f2 (29/11/2026): o degrau do topo (desnível por trecho) no detalhe e na armação da viga, como o TQS
desenha a V209 do Guilherme-Anna (00040209.DWG, fora do repositório): o N1 2 ø10 do balanço rebaixado (19/30, DFS 20)
passa reto pelo P18 para dentro do trecho alto; o N2 2 ø10 do vão começa no degrau, 2 cm dentro da face esquerda do
P18, com a perna de 39 cm para baixo; o degrau fica na face do pilar do lado do balanço; não há linha entre o balanço e
o pilar dentro da altura do balanço (peça monolítica).

Caso de teste (geometria própria, sem arquivo do TQS): V1 20/50 de s = 0 a 6,4 m sobre P1 (x 1,4 a 1,6) e P2 (x 6,3 a
6,5); balanço de 0 a P1 com 20/30 e o topo 20 cm abaixo (DFS 20, fundo alinhado); q = 24 kN/m; C25, CA-50, c = 2,5 cm,
φt = 5 mm, φ = 10 mm.

Oráculo à mão (NBR 6118:2023):
- degrau: a mudança do balanço (alterado) para a viga (DFS 0) num apoio vai para a face do pilar do lado do balanço,
  s = 1,40 m (a regra da seção, D-411);
- fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa (8.2.5); fbd = 2,25·η2·1,2825 (9.3.2.1): boa 2,8856, má 2,0199 MPa;
  fyd = 500/1,15 = 434,78 MPa;
- As,calc/As,ef (9.4.2.5; Eng. Rodrigo 29/11/2026: sem aço além do necessário), só na perna do lado alto: As,calc =
  a As exigida na seção «Apoio P1» do dimensionamento (entrada, validada nos testes do V.5); As,ef = as barras de cima
  que passam o degrau, 4 φ10 = 4·0,7854 = 3,1416 cm²; r = As,calc/As,ef;
- lado baixo: a barra de cima do balanço segue reta no trecho alto a y = 50 − 20 − 2,5 − 0,5 − 0,5 = 26,5 cm do fundo
  (≤ 30 cm com h < 60: boa aderência, 9.3.1); ℓb = 10/4·434,78/2,8856 = 376,7 mm (9.4.2.4); ℓb,nec = máx(ℓb;
  0,3ℓb; 10φ; 10 cm) = 38 cm, SEM a redução r (no degrau a barra baixa trabalha com a tensão toda; hipótese
  conservadora D-798, EST-ENC-DEGRAU no TQS V26: a barra baixa passa ℓb cheio além do degrau); acaba 38 cm além dele;
- lado alto: a barra começa no cobrimento da face do degrau, s = 1,40 + 0,025 = 1,425 m, com a perna para baixo de
  ℓb,nec = máx(0,7·r·ℓb; 0,3ℓb; 10φ; 10 cm) (gancho, 9.4.2.5) em má aderência (y = 50 − 2,5 − 0,5 = 47 cm > 30):
  ℓb = 10/4·434,78/2,0199 = 538,1 mm, para cima (≥ perna mínima ⌈11,5·1,0⌉ = 12 e ≤ h − 2c − 2φt = 50 − 5 − 1 =
  44 cm). Com r = 1 as duas dariam 38 cm; o TQS dá 39 na V209 (desenho com edição manual);
- corte no trecho alto em s = 1,60 m (onde as duas passam): a barra baixa a h − (c + φt + φ/2) − 20 = 50 − 3,5 − 20 =
  26,5 cm do fundo; a alta a 46,5 cm.
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.aplicacoes import viga_desenho as vd
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import montar_entrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

FCK, C, PHI_T, PHI = 25.0, 0.025, 5.0, 10.0
FYD = 500 / 1.15
FCTD = 0.7 * 0.3 * FCK ** (2 / 3) / 1.4
LB_BOA = PHI / 4 * FYD / (2.25 * FCTD) / 10            # cm
LB_MA = PHI / 4 * FYD / (2.25 * 0.7 * FCTD) / 10        # cm
S_DEGRAU = 1.40


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _entrada(desniveis=((0.0, 0.20), (1.5, 0.0))):
    return montar_entrada("V1", "V1", 0.20, 0.50, [(0.0, 0.0), (1.5, 0.0), (6.4, 0.0)],
                          [("P1", [(1.4, -0.1), (1.6, -0.1), (1.6, 0.1), (1.4, 0.1)]),
                           ("P2", [(6.3, -0.1), (6.5, -0.1), (6.5, 0.1), (6.3, 0.1)])],
                          secoes=[(0.0, 0.20, 0.30), (1.5, 0.20, 0.50)], desniveis=desniveis, dfs=0.0)


def _esforco(q=24.0, lbal=1.5, L=4.9):
    passo = 1.0 / 64.0
    xs = [-lbal + i * passo for i in range(int(round((L + lbal) / passo)) + 1)]
    mb = -q * lbal ** 2 / 2
    r_v = q * L / 2 - mb / L
    ms = [(-q * (x + lbal) ** 2 / 2) if x <= 0 else (mb + r_v * x - q * x * x / 2) for x in xs]
    vs = [(-q * (x + lbal)) if x <= 0 else (r_v - q * x) for x in xs]
    i = min(range(len(xs)), key=lambda k: abs(xs[k]))
    xs.insert(i + 1, xs[i])
    ms.insert(i + 1, ms[i])
    vs.insert(i + 1, r_v)
    return EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, tuple(x + lbal for x in xs), tuple(ms),
                                                     tuple(vs)),))


def _armada(ent=None):
    ent = ent or _entrada()
    res = dm.dimensionar_viga(ent, _esforco(), dm.ParametrosViga(fck=FCK, cobrimento=C, phi_estribo=PHI_T,
                                                                  phi_long=PHI))
    return res, am.armar_viga(res)


def test_degrau_vai_para_a_face_do_pilar_do_lado_do_balanco():
    ent = _entrada()
    assert ent.degraus == [(pytest.approx(S_DEGRAU), pytest.approx(0.20), 0.0)]
    assert ent.desnivel(0.5) == pytest.approx(0.20) and ent.desnivel(1.45) == 0.0 and ent.desnivel(3.0) == 0.0
    # topo alinhado: nada muda
    assert _entrada(desniveis=()).degraus == [] and _entrada(desniveis=()).desnivel(0.5) == 0.0


def test_barras_de_cima_interrompidas_no_degrau():
    _res, arm = _armada()
    assert LB_BOA == pytest.approx(37.67, abs=0.01) and 0.7 * LB_MA == pytest.approx(37.67, abs=0.01)
    de_cima = [b for b in arm.barras if b.face == am.SUPERIOR]
    # nenhuma barra de cima atravessa o degrau
    assert not any(b.s0 < S_DEGRAU - 1e-6 and b.s1 > S_DEGRAU + 0.38 + 1e-6 for b in de_cima)
    baixas = [b for b in de_cima if "degrau do topo" in b.descricao and b.s0 < S_DEGRAU]
    altas = [b for b in de_cima if "degrau do topo" in b.descricao and b.s0 > S_DEGRAU]
    assert baixas and altas
    as_calc = next(f.resultado.as_adotada for f in _res.flexao if f.rotulo == "Apoio P1")
    r = as_calc / (4 * math.pi * 1.0 ** 2 / 4)
    assert 0.5 < r < 1.0                                   # 2,514/3,1416 = 0,80 neste caso
    reto = math.ceil(max(LB_BOA, 0.3 * LB_BOA, 10.0, 10.0) - 1e-6)            # sem r no lado baixo
    perna = math.ceil(max(0.7 * r * LB_MA, 0.3 * LB_MA, 10.0, 10.0) - 1e-6)
    assert (reto, perna) == (38, 31)                       # 37,67 e 0,7·0,80·53,81 = 30,15
    for b in baixas:                   # reta, ℓb,nec além da face do degrau, sem perna no trecho alto
        assert b.s1 == pytest.approx(S_DEGRAU + reto / 100) and b.gancho_d == 0.0
    for b in altas:                    # do cobrimento da face do degrau, perna ℓb,nec para baixo
        assert b.s0 == pytest.approx(S_DEGRAU + C) and b.gancho_e == perna
    assert not any("degrau" in a for a in arm.avisos)


def test_perna_que_nao_cabe_fica_limitada_com_aviso():
    """φ16 com q = 60 kN/m: 0,7·r·ℓb em má aderência (ℓb = 16/4·434,78/2,0199 = 86,1 cm) passa de 44 cm."""
    ent = _entrada()
    res = dm.dimensionar_viga(ent, _esforco(q=60.0), dm.ParametrosViga(fck=FCK, cobrimento=C, phi_estribo=PHI_T,
                                                                       phi_long=16.0))
    arm = am.armar_viga(res)
    altas = [b for b in arm.barras if b.face == am.SUPERIOR and "degrau do topo" in b.descricao
             and b.s0 > S_DEGRAU and b.phi == 16.0]
    assert altas and all(b.gancho_e == 44 for b in altas)
    assert sum("não cabe no trecho alto" in a for a in arm.avisos) == 1


def test_corte_no_trecho_alto_poe_a_barra_baixa_abaixo():
    ent = dataclasses.replace(_entrada(), cortes_extras=((1.60, "X"),))
    res, arm = _armada(ent)
    corte = next(c for c in am.cortes(arm, res) if c.secao == am.CORTE_PEDIDO)
    baixa = next(b for b in arm.barras if b.face == am.SUPERIOR and "degrau" in b.descricao and b.s0 < S_DEGRAU)
    alta = next(b for b in arm.barras if b.face == am.SUPERIOR and "degrau" in b.descricao and b.s0 > S_DEGRAU)
    ys = {p.marca: p.y for p in corte.barras}
    assert ys[arm.marca(baixa)] == pytest.approx(50 - 3.5 - 20)
    assert ys[arm.marca(alta)] == pytest.approx(50 - 3.5)


def test_elevacao_com_degrau_e_barra_baixa_sob_o_topo_rebaixado():
    res, arm = _armada()
    v = vd._Viga(res, arm)
    E = vd.E
    assert v.H == pytest.approx(50 / E) and v.yt(0.5) == pytest.approx(30 / E) and v.yb(0.5) == 0.0
    v.elevacao()
    m = v.d.m
    x = S_DEGRAU * 100 / E
    linhas = [[(a / m, b / m) for a, b in o.primitiva.pontos] for o in v.d.objetos
              if o.nivel == vd.N_TEXTOS and o.primitiva is not None and o.primitiva.tipo == "Linha"]
    verticais = [sorted(y for _x, y in ln) for ln in linhas
                 if all(abs(px - x) < 1e-6 for px, _y in ln)]
    # o degrau: do topo do balanço ao topo da viga; nenhuma linha dentro da altura do balanço (monolítico)
    assert [pytest.approx(30 / E), pytest.approx(50 / E)] in verticais
    assert not any(lo < 30 / E - 1e-6 and hi > 1e-6 for lo, hi in verticais)
    # topo do balanço a 30/E e do resto a 50/E
    horizontais = {(round(a[0], 4), round(b[0], 4), round(a[1], 4)) for a, b in linhas if abs(a[1] - b[1]) < 1e-9}
    assert any(y == round(30 / E, 4) and x0 <= 0.0 + 1e-3 for x0, _x1, y in horizontais)
    # a barra baixa fica sob o topo do balanço em toda a extensão dela, também no trecho alto
    baixa = next(b for b in arm.barras if b.face == am.SUPERIOR and "degrau" in b.descricao and b.s0 < S_DEGRAU)
    alta = next(b for b in arm.barras if b.face == am.SUPERIOR and "degrau" in b.descricao and b.s0 > S_DEGRAU)
    c = (C * 100 + PHI_T / 10)
    assert v.yt_min(baixa.s0, baixa.s1) - (c + baixa.phi / 20) / E == pytest.approx((30 - 3.5) / E)
    assert v.yt_min(alta.s0, alta.s1) - (c + alta.phi / 20) / E == pytest.approx((50 - 3.5) / E)
