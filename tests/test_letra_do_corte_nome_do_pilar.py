"""CAL.23 (25/12/2026): no detalhe das vigas, a letra do corte de baixo caía sobre o nome do pilar (V801 da OBRA-2, «A»
sobre «P29»), sobre a linha do pilar (V310 da OBRA-3) e sobre a perna do grampo de ancoragem (V302 da OBRA-3).

Oráculo: a folga entre as caixas da letra e dos outros textos, medida pelo documento (geometria independente do gerador,
`colisao_textos`), e a posição à mão (cm de papel, 1:50): a base do nome fica a 0,80 da face de baixo da viga; a letra, de
0,272 · 0,8 = 0,2176 de comprimento, para a 0,10 dele, com o topo em −0,90."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import pilar_detalhe as pd
from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import colisao_textos as ct
from estructo.desenho import fonte_romans as fr
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_grampo_ancoragem import _caso as _grampo
from tests.test_vigas_v6_armacao import _dois_vaos, _par, _viga

M = vd.E / 100.0


def _documento(s_corte, inclinacao=0.0):
    viga = replace(_viga([0.0, 3.0, 6.0]), cortes_extras=((s_corte, "B"),), inclinacao=inclinacao)
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(20.0, 3.0),)), _par())
    return vd.documento(res, am.armar_viga(res), "V1")


def _separacao(p, q):
    """Distância entre dois retângulos convexos pelos eixos separadores (negativa: sobrepostos), em cm de papel."""
    d = -math.inf
    for r in (p, q):
        for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
            n = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (y1 - y0) / n, (x0 - x1) / n
            a, b = [x * ux + y * uy for x, y in p], [x * ux + y * uy for x, y in q]
            d = max(d, min(b) - max(a), min(a) - max(b))
    return d / M


def _letra_de_baixo(doc, letra):
    """(caixa da letra do símbolo de baixo, folga até o texto mais perto, linhas que a cruzam, fora as do próprio símbolo)."""
    setas = {tuple(p) for o in doc.objetos if o.primitiva is not None and len(o.primitiva.pontos) == 7
             for p in o.primitiva.pontos}
    textos, linhas = ct.textos_e_linhas(doc, largura=fr.largura_do_texto)[:2]
    em_pe = [r for t, r, *_ in textos if t == letra and abs(r[1][0] - r[0][0]) < 1e-6]
    caixa = min(em_pe, key=lambda r: r[0][1])
    folga = min(_separacao(caixa, r) for _t, r, *_ in textos if r is not caixa)
    q = ct._encolher(caixa, 0.0001 * vd.E)
    return caixa, folga, [(a, b) for a, b in linhas if tuple(a) not in setas and any(ct._cruza(a, b, q[i], q[(i + 1) % 4]) 
                                                                             for i in range(4))]


@pytest.mark.parametrize("inclinacao", [0.0, 0.11, -0.11, 0.2])
def test_letra_do_corte_livre_dos_pilares(inclinacao):
    """O corte pedido passa a cada 5 cm pelos dois lados do pilar do meio (P2), também em rampa."""
    for i in range(25):
        _caixa, folga, linhas = _letra_de_baixo(_documento(2.4 + 0.05 * i, inclinacao=inclinacao), "B")
        assert folga >= 0.08 and linhas == []


def test_simbolo_desce_so_onde_ha_pilar():
    """Longe do pilar o símbolo fica onde estava: base da letra em −0,85 − 0,17 = −1,02. Junto do nome, o topo fica em
    −0,90. Sobre o pilar, a 0,10 da quebra, que desce 0,19: −0,80 − 0,19 − 0,10 = −1,09."""
    w = pd.largura("B", 0.272)
    face = 3.0 + 0.20 / 2                                   # pilar de 20 cm com o eixo em 3,0
    for s, base in ((4.5, -1.02), (face + 0.25, -0.90 - w), (face - 0.10, -1.09 - w)):
        caixa, *_ = _letra_de_baixo(_documento(s), "B")
        assert min(y for _x, y in caixa) / M == pytest.approx(base, abs=1e-6)


def test_grampo_de_ancoragem_abaixo_do_simbolo_do_corte():
    """V302 da OBRA-3: com o corte junto do apoio extremo, os grampos descem para baixo do símbolo, como os dos
    negativos já sobem (D-3132). Longe dele ficam onde estavam: a perna de trás em −0,8 − 0,1 − 0,2 − 0,1 = −1,20."""
    res, arm = _grampo()
    alturas = {}
    for s in (0.3, 3.6, 4.7):
        r = replace(res, entrada=replace(res.entrada, cortes_extras=((s, "B"),)))
        doc = vd.documento(r, arm, "V1")
        _caixa, folga, linhas = _letra_de_baixo(doc, "B")
        assert folga >= 0.08 and linhas == []
        alturas[s] = max(p[1] for o in doc.objetos if o.ferro is not None and o.ferro.marca == arm.marca(arm.grampos_ancoragem[0])
                         for p in o.ferro.pontos if p[1] < 0) / M
    assert alturas[3.6] == pytest.approx(-1.20, abs=1e-6)
    assert alturas[0.3] < -1.20 and alturas[4.7] < -1.20


def test_linha_da_face_nao_cruza_a_seta_que_desceu():
    """A linha da face começa a 1,20 da viga e a seta, sem descer, tem a haste a 0,85 + 0,30 = 1,15. A seta que desce junto do
    pilar passa de 1,20: a linha começa abaixo dela."""
    desceram = 0
    for i in range(25):
        doc = _documento(2.4 + 0.05 * i)
        seta = min((o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and len(o.primitiva.pontos) == 7),
                   key=lambda p: (p[0][1], abs(p[0][0] - (2.4 + 0.05 * i))))
        if seta[0][1] / M > -0.86:
            continue
        x0, x1, fundo = min(p[0] for p in seta), max(p[0] for p in seta), min(p[1] for p in seta)
        faces = [o.primitiva.pontos for o in doc.objetos if o.nivel == vd.N_FACES]
        abaixo = [f for f in faces if x0 < f[0][0] < x1 and min(p[1] for p in f) < 0]
        desceram += len(abaixo)
        assert all(max(p[1] for p in f) <= fundo + 1e-9 for f in abaixo)
    assert desceram
