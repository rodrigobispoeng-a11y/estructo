"""Pilar nascendo em viga (pedido do Eng. Rodrigo, 18/11/2026; D-410).

Caso: a viga biapoiada da fatia 1 (V1 20 × 50 de (0; 0) a (5; 0), eixo começando em x = 0, logo s = x) recebe o
pilar P3, que nasce na viga no Térreo e morre no Térreo (um lance até a Cobertura), centro em (2,00; 0).

Oráculo à mão: a seção do P3 projetada no eixo da viga (direção x):
- P3 20 × 30 sem rotação: a dimensão ao longo de x é b = 0,20 → faces em s = 2,00 ∓ 0,10 = 1,90 e 2,10;
- P3 girado de 90°: a dimensão ao longo de x passa a ser h = 0,30 → faces em 1,85 e 2,15;
- P3 fora da viga (centro em y = 0,30 > bw/2 = 0,10): não nasce nela;
- pilar que nasce no solo não entra.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Pavimento
from estructo.vigas import processamento as pr

from test_fatia_viga_grelha import caso
from test_grelha_pavimento import _pilar


def _com_pilar(y=0.0, angulo=0.0, nasce_em="Viga"):
    proj, ed, ter, v = caso(q=20.0)
    ed.pavimentos.append(Pavimento("Cobertura", 6.0, 3.0, "Cobertura"))
    _pilar(ed, "P3", 2.0, y, ter, ter, b=0.20, h=0.30, nasce_em=nasce_em, angulo=angulo)
    return proj, ed, ter, v


def _nascendo(**kw):
    proj, ed, ter, v = _com_pilar(**kw)
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    vp = proc.vigas[v.id]
    assert vp.ok, vp.erro
    return vp.armacao.pilares_nascendo


def test_faces_do_pilar_que_nasce_na_viga():
    (p3,) = _nascendo()
    assert p3.nome == "P3"
    assert (p3.s0, p3.s1) == (pytest.approx(1.90, abs=1e-9), pytest.approx(2.10, abs=1e-9))


def test_pilar_girado_projeta_a_outra_dimensao():
    (p3,) = _nascendo(angulo=math.pi / 2)
    assert (p3.s0, p3.s1) == (pytest.approx(1.85, abs=1e-9), pytest.approx(2.15, abs=1e-9))


def test_pilar_fora_da_largura_nao_nasce_na_viga():
    assert _nascendo(y=0.30) == []


def test_pilar_no_solo_nao_entra():
    """O mesmo P3 vinculado no solo é apoio, não pilar nascendo (só a seleção; sem resolver a grelha)."""
    proj, ed, ter, v = _com_pilar(nasce_em="Vinculado no solo")
    assert pr.pilares_nascendo(ed, ter.id, pr.en.entrada_da_viga(ed, ter.id, v.id)) == []


def test_desenho_tem_o_pilar_acima_da_viga():
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    proj, ed, ter, v = _com_pilar()
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    dxf = sf.dxf_da_vista(vd.documento(vp.dimensionamento, vp.armacao))
    textos = [e for e in dxf.modelspace().query("TEXT") if e.dxf.text == "P3"]
    assert len(textos) == 1
    assert textos[0].dxf.insert.y > 0          # acima da viga (a face de baixo da viga é y = 0 na elevação)


def test_arranque_do_pilar_em_dois_ferros_em_L():
    """Exemplo P109 do escritório (18/11/2026): dois L por dentro das faces do P3 (1,90 e 2,10), afastados
    c + φt + φ/2 = 3,0 + 0,5 + 0,8 = 4,3 cm, de pouco antes da quebra (revisão do Eng. Rodrigo, 18/11/2026: o ferro
    «morre» 0,1 cm de papel antes, 0,1 × 50 = 5 cm; quebra 15 cm acima do topo → 0,50 + 0,15 − 0,05 = 0,60 m) até
    2 × 4,3 = 8,6 cm acima da face de baixo, com o pé de 20 cm (a largura do pilar) para fora. Medidas reais em m."""
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v = _com_pilar()
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    doc = vd.documento(vp.dimensionamento, vp.armacao)
    ls = sorted((o.primitiva.pontos for o in doc.objetos if o.nivel == vd.N_FERRO and o.primitiva is not None),
                key=lambda p: p[0][0])
    esperado = [[(1.943, 0.60), (1.943, 0.086), (1.743, 0.086)], [(2.057, 0.60), (2.057, 0.086), (2.257, 0.086)]]
    assert len(ls) == 2
    for pts, ok in zip(ls, esperado):
        assert [tuple(p) for p in pts] == [pytest.approx(q, abs=1e-6) for q in ok]


def test_pilar_da_largura_da_viga_interrompe_a_face_de_cima():
    """P3 20 × 30 sem rotação: largura transversal h = 0,30 > bw = 0,20 → a face de cima continua; girado de 90°, a
    largura transversal é b = 0,20 = bw → a face de cima (y = 0,50 m) não passa entre as faces 1,85 e 2,15."""
    from estructo.aplicacoes import viga_desenho as vd
    for angulo, interrompe in ((0.0, False), (math.pi / 2, True)):
        proj, ed, ter, v = _com_pilar(angulo=angulo)
        vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
        (p3,) = vp.armacao.pilares_nascendo
        assert p3.largura == pytest.approx(0.30 if angulo == 0.0 else 0.20, abs=1e-9)
        doc = vd.documento(vp.dimensionamento, vp.armacao)
        topo = [o.primitiva.pontos for o in doc.objetos if o.nivel == vd.N_TEXTOS and o.primitiva is not None
                and len(o.primitiva.pontos) == 2 and all(abs(p[1] - 0.50) < 1e-6 for p in o.primitiva.pontos)]
        passa = any(min(p[0] for p in pts) < 2.0 < max(p[0] for p in pts) for pts in topo)
        assert passa is not interrompe


def test_nota_dos_arranques_abaixo_do_detalhe():
    """D-410 (resposta do Eng. Rodrigo, 18/11/2026): a nota de prever os arranques, abaixo de todo o detalhe."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    proj, ed, ter, v = _com_pilar()
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    msp = sf.dxf_da_vista(vd.documento(vp.dimensionamento, vp.armacao)).modelspace()
    (nota,) = [e for e in msp.query("TEXT") if e.dxf.text.startswith("Nota:")]
    assert "arranques" in nota.dxf.text
    assert all(nota.dxf.insert.y < e.dxf.insert.y for e in msp.query("TEXT") if e is not nota)
