"""CAL.22 (25/12/2026): na viga curta com armadura de pele (V117 da OBRA-2, de menos de 1 m), a linha da face do apoio
passava sobre o texto «(costela)» e sobre a letra do corte.

Oráculo à mão (cm de papel, 1:50, texto de 0,2), a partir da barra de pele: o texto vai de 0,05 a 0,25 e o parêntese da
Romans sobe mais 0,04; a linha para em 0,25 + 0,03 + 0,08 = 0,36. O texto tem 1,76 de largura, 0,88 para cada lado do meio
da barra. No vão livre de 0,6 m as faces ficam a 0,6 do meio (dentro do texto); no de 6,0 m, a 6,0 (fora), e a linha segue
inteira pela costela."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.aplicacoes import pilar_detalhe as pd
from estructo.aplicacoes import viga_desenho as vd
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


def _caso(vao, s0, s1):
    """Viga 20 × 96 com a pele de `s0` a `s1`; devolve (documento, y da pele, x das faces, meio e largura do texto)."""
    res = dm.dimensionar_viga(_viga([0.0, vao], h=0.96), EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, vao),)), _par())
    pele = am.BarraViga(am.PELE, 8, 8.0, s0, s1, 0.0, 0.0, "pele", papel=am.PELE)
    arm = am.armar_viga(res)
    arm.barras = [b for b in arm.barras if b.face != am.PELE] + [pele]
    arm.numerar()
    doc = vd.documento(res, arm, "V1")
    m = vd.E / 100.0
    texto = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "(costela)")
    x, y = texto.pontos[0]
    faces = [o.primitiva.pontos for o in doc.objetos if o.nivel == vd.N_FACES]
    return faces, x / m, y / m - 0.05, pd.largura("(costela)"), m


def _no_texto(faces, x, y, w, m):
    """Linhas de face que passam na caixa do texto."""
    return [f for f in faces if x < f[0][0] / m < x + w
            and min(p[1] for p in f) / m < y + 0.25 - 1e-6 and max(p[1] for p in f) / m > y + 0.05 + 1e-6]


def test_linha_da_face_para_acima_da_costela():
    faces, x, y, w, m = _caso(0.6, -0.1, 0.7)
    sobre = [f for f in faces if x < f[0][0] / m < x + w]
    assert sobre                                             # há face na largura do texto
    assert _no_texto(faces, x, y, w, m) == []
    # continua acima do texto, até 0,36 da barra
    assert any(min(p[1] for p in f) / m == pytest.approx(y + 0.36, abs=1e-6) for f in sobre)


def test_viga_longa_a_linha_da_face_segue_pela_costela():
    faces, x, y, w, m = _caso(6.0, -0.1, 6.1)
    assert not [f for f in faces if x < f[0][0] / m < x + w]
    assert any(min(p[1] for p in f) / m < y and max(p[1] for p in f) / m > y + 0.36 for f in faces)


def test_linha_da_face_nao_cruza_a_letra_do_corte():
    """Corte a cada 6 cm num vão de 0,6 m: a letra, de 0,272 de altura e deitada, cai sobre a face da direita em alguns
    passos, e nenhuma linha de face entra na caixa dela."""
    letras = 0
    for i in range(1, 12):
        res = dm.dimensionar_viga(_viga([0.0, 0.6], h=0.96), EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 0.6),)), _par())
        arm = am.armar_viga(res)
        v = vd._Viga(res, arm)
        corte = replace(v.cortes[0], s=i * 0.06)
        v.rebatidas()
        v.simbolos_corte(corte, "A")
        v.faces(v.y_inf, v.H + vd.FACES_ACIMA)
        for o in v.d.objetos:
            if o.anotacao is None or o.anotacao.texto != "A":
                continue
            (x, y), h, w = o.anotacao.pontos[0], 0.272 * v.d.m, pd.largura("A", 0.272) * v.d.m
            for f in v.d.objetos:
                if f.nivel == vd.N_FACES and x - h < f.primitiva.pontos[0][0] < x:
                    letras += 1
                    ys = [p[1] for p in f.primitiva.pontos]
                    assert max(ys) <= y + 1e-9 or min(ys) >= y + w - 1e-9
    assert letras                                            # em algum passo a face cai na largura da letra
