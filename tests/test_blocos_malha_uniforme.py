"""Blocos de estacas fora de grade retangular (2-1-2, 3-2-3, 4-3-4…) com MALHA UNIFORME no fundo, como os modelos do
escritório (D-437): B1 de 5 estacas das referências de 22/11/2026, B2 de 8 (prancha 004) e B13 de 11 (prancha 007),
todos fora do repositório.

Oráculos:
1. Seção (cálculo à mão, abaixo): a malha uniforme leva, em cada direção, a maior soma das componentes das forças dos
   tirantes que atravessam um corte perpendicular à direção (equilíbrio da seção da treliça, Blévot/Fusco).
2. B1 do escritório: 190 × 240 × 100 cm, estacas ø40 em (±60, ±85) e (0, 0), pilar 30 × 30, c = 3, emb = 5, com
   As pequenos (o mínimo construtivo): «10 N2 ø10 C/25» (malha x, reto 183), «8 N4 ø10 C/25» (malha y, reto 233),
   «2x12 N3 ø6.3 C/20» (gaiola x), «2x10 N5 ø6.3 C/20» (gaiola y, reto 232), «2x5 N1 ø6.3 C/20 C=444» (pele
   130/184/130).
"""
import math
from types import SimpleNamespace as NS

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo


def _trelica():
    """Dois tirantes: A(−1, 0)–B(1, 0) com 4 cm² e C(0; 0,5)–D(1; −0,5) com 2 cm², a 45°."""
    nos = [NS(xyz=(-1.0, 0.0, 0.0)), NS(xyz=(1.0, 0.0, 0.0)), NS(xyz=(0.0, 0.5, 0.0)), NS(xyz=(1.0, -0.5, 0.0))]
    barras = [NS(barra=NS(tipo="tirante", i=0, j=1), forca=10.0, as_nec=4e-4),
              NS(barra=NS(tipo="tirante", i=2, j=3), forca=5.0, as_nec=2e-4),
              NS(barra=NS(tipo="biela", i=0, j=2), forca=-9.0, as_nec=0.0)]
    return NS(modelo=NS(nos=nos), barras=barras)


def test_secao_da_malha_uniforme():
    """Cortes no meio dos nós (x = −0,5 e 0,5; y = −0,25 e 0,25):
    x = −0,5: só AB → 4; x = 0,5: AB + CD·cos 45° = 4 + 2·0,7071 = 5,414 → As,x = 5,414 cm².
    y = ±0,25: só CD, 2·sen 45° = 1,414 → As,y = 1,414 cm² (AB, em y = 0, não atravessa nenhum corte de y)."""
    as_x, as_y = ar.secoes_uniformes(_trelica())
    assert as_x == pytest.approx(4 + 2 * math.sqrt(0.5))
    assert as_y == pytest.approx(2 * math.sqrt(0.5))


def _b1():
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.60, 0.85), (0.60, 0.85), (0.0, 0.0), (-0.60, -0.85), (0.60, -0.85)], 1))
    return Bloco("B1", ((-0.95, -1.20), (0.95, -1.20), (0.95, 1.20), (-0.95, 1.20)), 1.00, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.30, 0.30)),), embutimento=0.05,
                 cobrimento=0.03)


NEC = ar.Necessidades(as_face=0.5, as_uniforme_x=4.0, as_uniforme_y=4.0)


def test_b1_fora_de_grade_vai_para_a_malha_uniforme():
    assert not ar.em_grade(_b1())
    arm = ar.armar_bloco(_b1(), NEC)
    por = {(p.familia): p for p in arm.pecas}
    assert [p.familia for p in arm.pecas] == ["pele", "malha x", "gaiola x", "malha y", "gaiola y"]
    assert [p.marca for p in arm.pecas] == [1, 2, 3, 4, 5]
    mx, my, gx, gy, pele = por["malha x"], por["malha y"], por["gaiola x"], por["gaiola y"], por["pele"]
    assert (mx.bitola, mx.quantidade, mx.espacamento_cm, mx.trechos[1]) == (10.0, 10, 25, 183)
    assert (my.bitola, my.quantidade, my.espacamento_cm, my.trechos[1]) == (10.0, 8, 25, 233)
    assert (gx.bitola, gx.quantidade, gx.espacamento_cm, gx.grupos) == (6.3, 12, 20, 2)
    assert (gy.bitola, gy.quantidade, gy.espacamento_cm, gy.grupos, gy.trechos[1]) == (6.3, 10, 20, 2, 232)
    assert (pele.bitola, pele.quantidade, pele.espacamento_cm, pele.trechos) == (6.3, 5, 20, (130, 184, 130))


def test_grade_retangular_continua_com_faixas():
    """3 × 3 e 2 × 2 estão em grade (as faixas sobre as estacas do B10 e do B6 de 24); 2-1-2 e 3-2-3 não."""
    def bloco(pts):
        est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(pts, 1))
        return Bloco("B", ((-3, -3), (3, -3), (3, 3), (-3, 3)), 1.0, est, (PilarNoBloco("P", 0, 0, retangulo(.3, .3)),))
    assert ar.em_grade(bloco([(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1)]))
    assert ar.em_grade(bloco([(x, y) for x in (-1, 1) for y in (-1, 1)]))
    assert not ar.em_grade(bloco([(-1, 1), (0, 1), (1, 1), (-0.5, 0), (0.5, 0), (-1, -1), (0, -1), (1, -1)]))


def test_malha_com_as_do_calculo():
    """A malha leva o maior entre o As da seção e o de distribuição; ø10 C/25 dá 10·0,785 = 7,85 cm² em 233 cm: com
    As,x = 9 cm² o espaçamento cai de 1 em 1 cm até n·A ≥ 9 (largura 240 − 2·3 − 2·0,63 = 232,74 cm; C/22:
    ⌊232,74/22⌋ + 1 = 11 barras, 8,64 < 9; C/21: ⌊11,08⌋ + 1 = 12 barras, 9,42 ≥ 9)."""
    arm = ar.armar_bloco(_b1(), ar.Necessidades(as_face=0.5, as_uniforme_x=9.0, as_uniforme_y=1.0))
    mx = next(p for p in arm.pecas if p.familia == "malha x")
    assert (mx.bitola, mx.espacamento_cm, mx.quantidade) == (10.0, 21, 12)


def _doc_b1():
    from estructo.aplicacoes import bloco_maior_desenho as bm
    return bm.documento(_b1(), ar.armar_bloco(_b1(), NEC))


def test_desenho_do_b1_como_o_escritorio():
    """Planta sem barras (só as faixas: a malha por fora da gaiola, «8 N4 C/25» sobre «2x10 N5 C/20»), cortes pela
    linha de baixo (A-A, 2 estacas, cota 120) e pela coluna da direita (B-B, cota 130 + 40), croquis da gaiola e da
    malha embaixo de cada corte."""
    from estructo.aplicacoes import bloco_desenho as bd
    doc = _doc_b1()
    assert not [o for o in doc.objetos if o.nivel == bd.N_BARRA_PLANTA]
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert {"B1", "PLANTA", "CORTE  A - A", "CORTE  B - B", "183", "233", "184", "130"} <= set(textos)
    cotas = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"}
    assert {"120", "130", "40", "190", "240", "100"} <= cotas
    from estructo.desenho import ferro_desenho as fdz
    faixas = sorted(fdz.texto_faixa_escritorio(o.ferro) for o in doc.objetos if o.ferro is not None and o.ferro.faixa)
    assert faixas == sorted(["10 N2 C/25", "2x12 N3 C/20", "8 N4 C/25", "2x10 N5 C/20", "2x5 N1 C/20"])


@pytest.mark.parametrize("qual", ["B1", "B10", "BE25"])
def test_chamada_logo_abaixo_do_croqui(qual):
    """A chamada de cada croqui fica logo abaixo dele (até 4·t do fundo da peça), nunca solta na folha: o #548 passou
    a mover a chamada junto do croqui e o desenho dos blocos a movia de novo (dobro do deslocamento)."""
    from estructo.aplicacoes import bloco_desenho as bd
    if qual == "B1":
        doc = _doc_b1()
    elif qual == "B10":
        import tests.test_blocos_maior as tm
        from estructo.aplicacoes import bloco_maior_desenho as bm
        doc = bm.documento(tm._b10(), ar.armar_bloco(tm._b10(), tm.NEC))
    else:
        import tests.test_blocos_duas_estacas as t2
        from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
        b = t2._be25()
        doc = b2.documento(b, ar.armar_duas_estacas(b, t2.NEC, ar.Parametros(bitola_min_inferior=16)))
    t = bd.TEXTO_MM * doc.aplicacao["escala"] / 1000.0
    n = 0
    for o in doc.objetos:
        fe = o.ferro
        if fe is None or fe.chamada is None:
            continue
        xs = [p[0] for p in fe.pontos]
        ys = [p[1] for p in fe.pontos]
        cx, cy = fe.chamada
        assert min(xs) - 1e-6 <= cx <= max(xs) + 1e-6, (fe.marca, fe.chamada, min(xs), max(xs))
        assert min(ys) - 4 * t <= cy <= max(ys), (fe.marca, fe.chamada, min(ys))
        n += 1
    assert n >= 2


def test_tres_d_do_b1_sem_ocorrencia_grave():
    from estructo.colisao import ocorrencias as oc
    from estructo.colisao.colocacao import barras_bloco
    arm = ar.armar_bloco(_b1(), NEC)
    barras, hosp, cont = barras_bloco(_b1(), list(arm.pecas))
    assert [o for o in oc.verificar(barras, hosp, cont) if o.severidade == "grave"] == []


def test_multiplicador_da_malha_d705():
    """D-705 (decisão de 29/11/2026, padrão do TQS): a malha uniforme vinda da treliça sai multiplicada por 1,25
    (Blévot, 1967: a armadura só em malha rompeu com ≈ 80 % da carga; 1/0,8 = 1,25). Oráculo: As,malha(1,25) =
    1,25 × As,malha(1,0) nas duas direções; a distribuição e as faces não mudam. B1 do escritório com Nd = 3000 kN."""
    from estructo.fundacoes.blocos import calculo as cl
    from estructo.fundacoes.blocos.cargas import ELU, Combinacao
    from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.criterios.catalogo import fundacoes
    assert parametros().mult_malha == 1.25
    assert [d.padrao for d in fundacoes.CRITERIOS if d.chave == "blocos_mult_malha"] == [1.25]
    comb = Combinacao("U1", ELU, (), Carregamento("U1", {"P1": Esforcos(N=3000.0)}, com_peso_proprio=False), False)
    r = cl.calcular_bloco(_b1(), [comb])
    n1, n2 = ar.necessidades(r), ar.necessidades(r, mult_malha=1.25)
    assert n1.as_uniforme_x > 0 and n1.as_uniforme_y > 0
    assert (n2.as_uniforme_x, n2.as_uniforme_y) == pytest.approx((1.25 * n1.as_uniforme_x, 1.25 * n1.as_uniforme_y))
    assert (n2.as_dist_x, n2.as_dist_y, n2.as_face) == (n1.as_dist_x, n1.as_dist_y, n1.as_face)
