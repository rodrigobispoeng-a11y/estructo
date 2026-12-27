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
from estructo.desenho import colisao_textos as ct
from estructo.desenho import fonte_romans as fr
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_grampo_ancoragem import _caso as _grampo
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
    """Corte pedido («B») a cada 6 cm num vão de 0,6 m, pelo documento inteiro: a letra, de 0,272 de altura e deitada, cai
    sobre a face da direita em alguns passos, e nenhuma linha de face entra na caixa dela."""
    letras = 0
    for i in range(1, 11):
        viga = replace(_viga([0.0, 0.6], h=0.96), cortes_extras=((i * 0.06, "B"),))
        res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 0.6),)), _par())
        doc = vd.documento(res, am.armar_viga(res), "V1")
        m = vd.E / 100.0
        for o in doc.objetos:
            if o.anotacao is None or o.anotacao.texto != "B" or o.anotacao.angulo == 0.0:
                continue
            (x, y), h, w = o.anotacao.pontos[0], 0.272 * m, pd.largura("B", 0.272) * m
            for f in doc.objetos:
                if f.nivel == vd.N_FACES and x - h < f.primitiva.pontos[0][0] < x:
                    letras += 1
                    ys = [p[1] for p in f.primitiva.pontos]
                    assert max(ys) <= y + 1e-9 or min(ys) >= y + w - 1e-9
    assert letras                                            # em algum passo a face cai na largura da letra


def _cruzados(doc):
    """Textos do documento cruzados por uma linha de face (`colisao_textos`, geometria independente do gerador)."""
    faces = [o.primitiva.pontos for o in doc.objetos if o.nivel == vd.N_FACES]
    achados = []
    for texto, ret in ct.textos_e_linhas(doc, largura=fr.largura_do_texto)[0]:
        q = ct._encolher(ret, 0.00005 * vd.E)
        if any(ct._cruza(a, b, q[i], q[(i + 1) % 4]) for a, b in faces for i in range(4)):
            achados.append(texto)
    return achados


def _textos(doc, texto):
    return [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == texto]


@pytest.mark.parametrize("inclinacao", [0.0, 0.11, -0.11, 0.2])
def test_linha_da_face_nao_cruza_a_secao_do_trecho(inclinacao):
    """V109 e V126 da OBRA-2: no trecho curto, o «b/h» passa para a direita do símbolo do corte e chega à face. Trechos de
    0,8 a 1,6 m com um corte no meio, também em rampa."""
    m, na_face = vd.E / 100.0, 0
    for i in range(9):
        a = 0.8 + 0.1 * i
        viga = replace(_viga([0.0, a, a + 3.0], h=0.50), secoes=((-1.0, 0.20, 0.30), (a, 0.20, 0.50)),
                       cortes_extras=((a / 2, "B"),), inclinacao=inclinacao)
        res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, a + 3.0),)), _par())
        doc = vd.documento(res, am.armar_viga(res), "V1")
        [t] = _textos(doc, "20/30")
        x, w = t.pontos[0][0], pd.largura("20/30", vd.T_SECAO) * m
        na_face += any(x < o.primitiva.pontos[0][0] < x + w for o in doc.objetos if o.nivel == vd.N_FACES)
        assert _cruzados(doc) == []
    assert na_face                                           # em algum trecho a face cai na largura do texto


def test_grampo_de_ancoragem_livre_da_linha_da_face_e_da_costela():
    """V801 da OBRA-2 e V902 da OBRA-3: a linha da face passava sobre a largura do grampo, a 45°, e a costela tracejada
    sobre o «C=…» dele. À mão: C = 2 · 48 + 25 = 121 cm, e a base do «C=…» fica a
    0,03 + 0,15 = 0,18 da tracejada."""
    res, arm = _grampo()
    arm.grampos_ancoragem = [replace(g, largura=25) for g in arm.grampos_ancoragem]
    arm.barras.append(am.BarraViga(am.PELE, 4, 8.0, -0.03, 5.03, 0.0, 0.0, "pele", papel=am.PELE))
    arm.numerar()
    doc = vd.documento(res, arm, "V1")
    m = vd.E / 100.0
    assert _textos(doc, "25") and _cruzados(doc) == []
    [tracejada] = [o.primitiva.pontos[0][1] for o in doc.objetos if o.nivel == vd.N_COSTELA]
    assert [(t.pontos[0][1] - tracejada) / m for t in _textos(doc, "C=121")] == pytest.approx([0.18, 0.18], abs=1e-6)


@pytest.mark.parametrize("face", [am.INFERIOR, am.SUPERIOR])
@pytest.mark.parametrize("largura", [14, 20, 25, 35, 45])
def test_valores_do_grampo_livres_da_linha_da_face(face, largura):
    """A perna de trás anda com a largura: a face cai ora no valor da largura, ora no da perna («48»)."""
    res, arm = _grampo()
    arm.grampos_ancoragem = [replace(g, largura=largura, face=face) for g in arm.grampos_ancoragem]
    arm.numerar()
    doc = vd.documento(res, arm, "V1")
    assert _textos(doc, "48") and _cruzados(doc) == []
