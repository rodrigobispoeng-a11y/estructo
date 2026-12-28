"""L.7c5 (05/12/2026, D-1140): armadura de canto da laje maciça apoiada (momentos volventes). Oráculos à mão, sem o código
do Estructo.

Regra (Pinheiro, Muzardo e Santos, «Lajes maciças», USP-EESC 2003, item 11.10): no canto entre duas bordas apoiadas sem
continuidade, malha de cima com, em cada direção, As ≥ as,x/2 (as,x a armadura positiva do centro, na direção mais
armada), até lx/5 das faces dos apoios.

Painel sintético: laje 4,0 × 5,0 m entre eixos, vigas 20 cm (cobrimento 3,0 cm), h = 10 cm, c = 2,5 cm, C30, CA-50.
Positivo em x ø 8 c/12: 0,5027/0,12 = 4,189 cm²/m (o maior); em y ø 6,3 c/12. Negativo de borda ø 6,3 c/20 nos quatro
lados, de −0,07 (ou 4,07 / 5,07) até 1,85 m da viga, distribuído de face + s/2 = 0,20 a 3,80 (y0, y1) e 0,20 a 4,80
(x0, x1), como a armação do Estructo o põe.

1. As,canto = 0,5 × 4,189 = 2,094 cm²/m; região a = lx/5 = 4,0/5 = 0,80 m a partir da face (0,10): de 0,10 a 0,90.
2. Já passam na região 4 barras do negativo de borda (0,20; 0,40; 0,60; 0,80): 4 × 0,3117 = 1,247 cm² em 0,80 m =
   1,559 cm²/m < 2,094. Faltam (2,094 − 1,559) × 0,80 = 0,428 cm² → 0,428/0,3117 = 1,37 → 2 ø 6,3, no meio dos
   espaços mais perto do canto: 0,30 e 0,50 (no canto de coordenada maior, 3,70 e 3,50 em x; 4,70 e 4,50 em y).
   Com elas: 6 × 0,3117/0,80 = 2,338 cm²/m ≥ 2,094.
3. Comprimento: ℓb (9.4.2.4, C30, boa aderência) = (6,3/4)·434,78/3,2582 = 210,2 mm. Da ponta na viga (−0,07) até
   0,90 + 0,2102 = 1,1102: 1,1802 m → 119 cm; com a dobra de 15 cm na viga e a ponta reta na laje: 134 cm, que sobe
   para o submúltiplo da barra de usina 150 → reta 135: [15, 135, 0], C = 150.
4. Sem o negativo de borda: faixa própria com s = mín(2h = 0,20; 0,20; 0,3117/2,094 = 0,1488) → 0,14 m;
   n = teto((0,80 − 0,14)/0,14) + 1 = 6, de 0,17 a 0,87; 6 × 0,3117/0,80 = 2,338 cm²/m.
5. Positivo menor (as,x = 2,08 cm²/m, ø 6,3 c/15, como as lajes do CT-25a): 0,5 × 2,078 = 1,039 ≤ 1,559: o negativo de
   borda já basta, nenhuma barra a mais.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import cantos as ct
from estructo.lajes import dimensionamento as dm
from estructo.lajes import painel as pn

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # D-2240: oráculos com os padrões de antes


def _painel(vizinha=""):
    apoios = {lado: pn.Apoio(lado, "v", "V", 0.20, 0.03, vizinha_id=(vizinha if lado in ("x1", "y1") else ""))
              for lado in pn.LADOS}
    return pn.Painel("L", "L1", 0.0, 0.0, 4.0, 5.0, 0.10, apoios, 2.0)


def _bordas():
    fs = [am.Faixa([(2.0, -0.07), (2.0, 1.78)], (0.2, 0.855), (3.8, 0.855), 19, "y0", "y", "y0"),
          am.Faixa([(2.0, 3.22), (2.0, 5.07)], (0.2, 4.145), (3.8, 4.145), 19, "y1", "y", "y1"),
          am.Faixa([(-0.07, 2.5), (1.78, 2.5)], (0.855, 0.2), (0.855, 4.8), 24, "x0", "x", "x0"),
          am.Faixa([(2.22, 2.5), (4.07, 2.5)], (3.145, 0.2), (3.145, 4.8), 24, "x1", "x", "x1")]
    return am.PosicaoLaje(2, dm.NEGATIVA_BORDA, dm.SUPERIOR, "y", 6.3, 0.20, [15, 185, 0], fs)


def _lp(bordas=True, phi_x=8.0, s_x=0.12, vizinha=""):
    pa = _painel(vizinha)
    camadas = [dm.Camada(dm.POSITIVA_2D, "x", dm.INFERIOR, bitola=phi_x, espacamento=s_x),
               dm.Camada(dm.POSITIVA_2D, "y", dm.INFERIOR, bitola=6.3, espacamento=0.12)]
    arm = am.ArmacaoLaje(pa, SimpleNamespace(camadas=camadas), [_bordas()] if bordas else [])
    return SimpleNamespace(painel=pa, armacao=arm, dimensionamento=SimpleNamespace(camadas=camadas))


def _armar(lp, **kw):
    return ct.armar(lp, 30.0, 500.0, dobra_viga_cm=15, dobra_no_vao=False, submultiplo=True, minimo_cm=100,
                    cobrimento=0.025, **kw)


def _canto(lp):
    return [p for p in lp.armacao.posicoes if p.papel == ct.PAPEL_CANTO]


def _ts(f):
    return [round(t, 4) for t in ct.posicoes_na_faixa(f, f.direcao)]


@pytest.mark.norma("NBR 6118", "19.3.3.2")
def test_canto_completa_o_negativo_de_borda_a_mao():
    lp = _lp()
    avisos = _armar(lp)
    (pos,) = _canto(lp)
    assert pos.bitola == 6.3 and pos.face == dm.SUPERIOR
    assert pos.trechos == [15, 135, 0] and pos.comprimento_cm == 150
    assert len(pos.faixas) == 8 and pos.quantidade == 16                     # 4 cantos × 2 direções × 2 barras
    por = {(f.canto, f.direcao): f for f in pos.faixas}
    assert _ts(por[(("x0", "y0"), "x")]) == [0.30, 0.50]
    assert _ts(por[(("x0", "y0"), "y")]) == [0.30, 0.50]
    assert _ts(por[(("x1", "y1"), "x")]) == [4.50, 4.70]
    assert _ts(por[(("x1", "y1"), "y")]) == [3.50, 3.70]
    # a barra em x do canto x0/y0 vai da viga (−0,07) a −0,07 + 1,35 = 1,28; a do canto x1 de 4,07 − 1,35 = 2,72
    xs = sorted(p[0] for p in por[(("x0", "y0"), "x")].eixo)
    assert xs == pytest.approx([-0.07, 1.28])
    assert sorted(p[0] for p in por[(("x1", "y0"), "x")].eixo) == pytest.approx([2.72, 4.07])
    assert len(avisos) == 8 and all("2,34 cm²/m" in a and "2,09 cm²/m" in a for a in avisos)


@pytest.mark.norma("NBR 6118", "19.3.3.2")
def test_canto_sem_negativo_de_borda_faixa_propria():
    lp = _lp(bordas=False)
    _armar(lp)
    (pos,) = _canto(lp)
    assert pos.espacamento == pytest.approx(0.14)
    f = next(f for f in pos.faixas if f.canto == ("x0", "y0") and f.direcao == "y")
    assert _ts(f) == pytest.approx([0.17, 0.31, 0.45, 0.59, 0.73, 0.87])


def test_canto_atendido_pelo_negativo_de_borda():
    lp = _lp(phi_x=6.3, s_x=0.15)
    assert _armar(lp) == [] and _canto(lp) == []


def test_canto_so_entre_bordas_sem_continuidade():
    assert ct.cantos_apoiados(_painel()) == [("x0", "y0"), ("x0", "y1"), ("x1", "y0"), ("x1", "y1")]
    assert ct.cantos_apoiados(_painel(vizinha="L2")) == [("x0", "y0")]
    pa = _painel()
    pa.apoios["y0"] = pn.Apoio("y0", "", "", 0.0, 0.025)                     # borda livre: não há canto apoiado
    assert ct.cantos_apoiados(pa) == [("x0", "y1"), ("x1", "y1")]


def test_extensao_e_fracao_pelos_criterios():
    lp = _lp()
    _armar(lp, fracao=0.25)                                                  # 0,25 × 4,189 = 1,047 ≤ 1,559
    assert _canto(lp) == []
    lp = _lp()
    _armar(lp, extensao=0.25)                                                # a = 1,00 m: 5 barras de 0,20 a 1,00
    (pos,) = _canto(lp)
    # já há 5 × 0,3117/1,00 = 1,559; faltam (2,094 − 1,559) × 1,00 = 0,536 cm² → 2 ø 6,3 (0,30 e 0,50)
    f = next(f for f in pos.faixas if f.canto == ("x0", "y0") and f.direcao == "x")
    assert _ts(f) == [0.30, 0.50]
    # reta: −0,07 até 0,10 + 1,00 + 0,2102 = 1,3102 → 138 cm; 15 + 138 = 153 → submúltiplo 200: [15, 185, 0]
    assert pos.trechos == [15, 185, 0]


def _edificio():
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from tests.test_fatia_laje_nervurada import _retangulo
    from tests.test_grelha_pavimento import _pilar
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate([(0, 0), (4, 0), (0, 5), (4, 5)]):
        _pilar(ed, f"P{i + 1}", x, y, fund, fund)
    for nome, pts in (("V1", [(0, 0), (4, 0)]), ("V2", [(0, 5), (4, 5)]), ("V3", [(0, 0), (0, 5)]),
                      ("V4", [(4, 0), (4, 5)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    laje = el.Laje("L1", tipo="Maciça", contorno=_retangulo(0, 0, 4, 5), espessura=0.10)
    laje.cargas += [el.CargaAplicada(valor=1.0), el.CargaAplicada(valor=2.0)]
    cob.lajes.append(laje)
    return proj, ed, cob


def test_canto_no_pavimento_e_na_planta_negativa():
    """A laje isolada 4 × 5 (CT-25a com uma laje só): os 4 cantos recebem a armadura de canto e as chamadas dela não
    tocam nenhum outro texto da planta negativa (chamadas, faixas, títulos das vigas, dos pilares e da laje)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    from estructo.lajes import processamento as lpr
    proj, ed, cob = _edificio()
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    (pos,) = [p for p in lp.armacao.posicoes if p.papel == ct.PAPEL_CANTO]
    assert len(pos.faixas) == 8
    doc = ld.documento(ed, cob, [lp], dm.SUPERIOR)
    objetos = doc.objetos
    mm = ld.E / 1000.0

    def caixa(t, centro=True):
        q = ld._caixa_texto(t, mm, centro)
        return (min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q))

    def tocam(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    cantos, outros = [], []
    for o in objetos:
        if o.ferro is not None:
            r = fd.representacao(o.ferro, ld.E, formato=fd.FORMATO_LAJE)
            (cantos if getattr(o.ferro, "chamada_de_canto", False) else outros).extend(caixa(t) for t in r.textos)
        elif getattr(o, "anotacao", None) is not None and o.anotacao.tipo == "Texto":
            outros.append(caixa(o.anotacao, False))                      # títulos de vigas, pilares e da laje
    assert len(cantos) == 16                                              # 8 chamadas em duas linhas
    for i, a in enumerate(cantos):
        assert not any(tocam(a, b) for b in outros)
        assert not any(tocam(a, b) for b in cantos[i + 1:])


def test_perna_mais_estreita_que_a_regiao_do_canto():
    """D-4176 (VI.11l7), à mão, no canto x1/y1 e sem negativo de borda: a laje acaba em y = 4,40 (já com o cobrimento), a menos de lx/5 = 0,80 m da
    face de cima (4,90). A região em y vai de 4,41 a 4,90 = 0,49 m. Barras em y, na largura de 0,80 m: as 6 do item 4, de 4,40 a 5,07 = 67 cm
    (antes, 135 cm, até 3,72). Barras em x, na altura de 0,49 m: c/14, n = teto(0,35/0,14) + 1 = 4, a primeira a 7 cm da face; o comprimento não muda."""
    lp = _lp(bordas=False)
    for lado in ("x0", "y0"):
        lp.painel.apoios[lado] = pn.Apoio(lado, "", "", 0.0, 0.0)
    inf = float("inf")
    lp.limites = {"x": lambda t: (0.0, -inf, inf, None), "y": lambda t: (0.0, 4.40, inf, None)}
    ct.armar(lp, 30.0, 500.0, dobra_no_vao=False)
    achadas = {f.direcao: (p, f) for p in lp.armacao.posicoes for f in p.faixas}
    p, f = achadas["y"]
    assert p.trechos == [15, 67, 0] and f.quantidade == 6 and sorted(q[1] for q in f.eixo) == pytest.approx([4.40, 5.07])
    p, f = achadas["x"]
    assert p.trechos == [15, 135, 0] and f.quantidade == 4
    assert sorted((f.inicio[1], f.fim[1])) == pytest.approx([4.41, 4.83])
