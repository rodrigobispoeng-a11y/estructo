"""L.7c4 (05/12/2026, D-508): furo na laje maciça (NBR 6118:2023, 13.2.5.2 e 20.2). Oráculos à mão, sem o código do
Estructo.

Painel sintético: laje 4,0 × 5,0 m entre eixos, vigas 20 cm (cobrimento 3,0 cm), h = 10 cm, cobrimento da laje
c = 2,5 cm; furo de 60 × 60 cm de (1,70; 2,20) a (2,30; 2,80) (o CT-25d de docs/desenho/LAJES-REFERENCIA.md).

Positivo em x: ø 10, 40 barras de y = 0,16 a 4,84 (s = 4,68/39 = 0,12 m), reta de −0,07 a 4,07 com dobras de 5 cm
([5, 414, 5]).

1. Cortadas: as barras com o eixo a menos de c das faces do furo, 2,20 − 0,025 = 2,175 < y < 2,825: y = 0,16 + 0,12k
   → k = 17 a 22 (2,20; 2,32; 2,44; 2,56; 2,68; 2,80) = 6 barras. Ficam inteiras 17 antes (k = 0 a 16, até 2,08) e
   17 depois (k = 23 a 39, de 2,92).
2. Tocos: de −0,07 até 1,70 − 0,025 = 1,675 m: 1,745 m → 175 cm (para cima), com a dobra de 5 cm na viga: [5, 175, 0];
   e de 2,325 a 4,07 m: [0, 175, 5]; 6 barras cada.
3. Reforço: As,int = 6 × π·1,0²/4 = 6 × 0,7854 = 4,712 cm²; metade de cada lado 2,356 cm² → 2,356/0,7854 = 3,0 → 3 ø 10.
   ℓb (9.4.2.4, C30, CA-50, boa aderência): fctd = 0,7·0,3·30^(2/3)/1,4 = 1,4481 MPa; fbd = 2,25·1·1·1,4481 = 3,2582 MPa;
   ℓb = (10/4)·(500/1,15)/3,2582 = 333,6 mm ≥ 25ø = 250 mm. Além da face: máx(33,4; 50) = 50 cm → de 1,20 a 2,80 m:
   C = 160 cm. Sem o critério do escritório (0): de 1,70 − 0,3336 a 2,30 + 0,3336 → 126,7 → C = 127 cm.
   Posição: a primeira a c + ø/2 = 3,0 cm da face, a cada 5 cm: embaixo 2,17; 2,12; 2,07; em cima 2,83; 2,88; 2,93.
4. Dispensa (13.2.5.2), lx = 4,0 m: furo de 0,30 m ≤ lx/10 = 0,40 dispensa; 0,60 não; dois furos de 0,30 a 1,50 m
   (< lx/2 = 2,0) não; furo a 0,70 m da borda livre de y (< vão/4 = 5,0/4 = 1,25) não; laje 2 × 5 (λ = 2,5 > 2) não.
"""
from __future__ import annotations

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import furos as fu
from estructo.lajes import painel as pn

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # D-2240: oráculos com os padrões de antes

FURO = (1.70, 2.20, 2.30, 2.80)


def _painel(x1=4.0, y1=5.0, furos=(FURO,), livre=""):
    apoios = {lado: (pn.Apoio(lado, "", "", 0.0, 0.025) if lado == livre else pn.Apoio(lado, "v", "V", 0.20, 0.03))
              for lado in pn.LADOS}
    return pn.Painel("L", "L1", 0.0, 0.0, x1, y1, 0.10, apoios, 2.0, tuple(furos))


def _positivo_x():
    f = am.Faixa([(-0.07, 2.5), (4.07, 2.5)], (2.0, 0.16), (2.0, 4.84), 40, "", "x", "x")
    return am.PosicaoLaje(1, dm.POSITIVA_2D, dm.INFERIOR, "x", 10.0, 0.12, [5, 414, 5], [f])


def _ts(f):
    return [round(t, 4) for t in fu.posicoes_na_faixa(f)]


@pytest.mark.norma("NBR 6118", "13.2.5.2")
def test_barras_cortadas_e_tocos_a_mao():
    novas, cortadas, _av = fu.interromper([_positivo_x()], _painel(), FURO, 0.025)
    assert cortadas == {(dm.INFERIOR, "x"): [(6, 10.0, -0.07, 4.07)]}
    inteira = next(p for p in novas if p.trechos == [5, 414, 5])
    assert [f.quantidade for f in inteira.faixas] == [17, 17]
    assert _ts(inteira.faixas[0])[-1] == pytest.approx(2.08) and _ts(inteira.faixas[1])[0] == pytest.approx(2.92)
    esq = next(p for p in novas if p.trechos == [5, 175, 0])
    dir_ = next(p for p in novas if p.trechos == [0, 175, 5])
    for toco, (a, b) in ((esq, (-0.07, 1.675)), (dir_, (2.325, 4.07))):
        (f,) = toco.faixas
        assert f.quantidade == 6 and (f.eixo[0][0], f.eixo[1][0]) == pytest.approx((a, b))
        assert _ts(f) == pytest.approx([2.20, 2.32, 2.44, 2.56, 2.68, 2.80])
    # nenhuma barra inteira passa pelo furo nem a menos de c dele
    for f in inteira.faixas:
        assert not [t for t in fu.posicoes_na_faixa(f) if 2.175 < t < 2.825]


@pytest.mark.norma("NBR 6118", "13.2.5.2")
def test_reforco_a_mao():
    _n, cortadas, _av = fu.interromper([_positivo_x()], _painel(), FURO, 0.025)
    reforcos, avisos = fu.reforcar(cortadas, _painel(), FURO, 0.025, 30.0)
    assert len(reforcos) == 2
    for r in reforcos:
        assert (r.papel, r.face, r.direcao, r.bitola, r.trechos) == (fu.PAPEL_REFORCO, dm.INFERIOR, "x", 10.0,
                                                                     [0, 160, 0])
        (f,) = r.faixas
        assert f.quantidade == 3 and (f.eixo[0][0], f.eixo[1][0]) == pytest.approx((1.20, 2.80))
    assert sorted(_ts(reforcos[0].faixas[0]) + _ts(reforcos[1].faixas[0])) == pytest.approx(
        [2.07, 2.12, 2.17, 2.83, 2.88, 2.93])
    assert any("3 ø 10 C=160" in a and "4,71 cm²" in a for a in avisos)


def test_reforco_so_com_lb():
    _n, cortadas, _av = fu.interromper([_positivo_x()], _painel(), FURO, 0.025)
    reforcos, _avisos = fu.reforcar(cortadas, _painel(), FURO, 0.025, 30.0, alem_da_face=0.0)
    assert {r.trechos[1] for r in reforcos} == {127}


@pytest.mark.norma("NBR 6118", "13.2.5.2")
def test_dispensa_a_mao():
    pequeno = (1.85, 2.35, 2.15, 2.65)
    assert fu.dispensa(_painel(furos=(pequeno,)), pequeno) == []
    assert any("lx/10" in m for m in fu.dispensa(_painel(), FURO))
    outro = (3.45, 2.35, 3.75, 2.65)           # 1,30 m do primeiro (3,45 − 2,15)
    assert any("outro furo" in m for m in fu.dispensa(_painel(furos=(pequeno, outro)), pequeno, (pequeno, outro)))
    perto = (1.85, 4.00, 2.15, 4.30)           # a 0,70 m da borda livre y1
    assert any("borda livre" in m for m in fu.dispensa(_painel(furos=(perto,), livre="y1"), perto))
    estreita = (0.85, 2.35, 1.05, 2.55)
    assert any("uma direção" in m for m in fu.dispensa(_painel(x1=2.0, furos=(estreita,)), estreita))


def test_barra_sozinha_junto_do_furo_vai_para_o_reforco():
    """A faixa de 0,10 de 2,10 a 2,90 (9 barras): cortadas 2,20 a 2,80 (7); sobram 2,10 e 2,90, uma de cada lado,
    que também são cortadas (item 1 da D-508): 9 barras cortadas, nenhuma inteira."""
    f = am.Faixa([(-0.07, 2.5), (4.07, 2.5)], (2.0, 2.10), (2.0, 2.90), 9, "", "x", "x", True)
    pos = am.PosicaoLaje(1, dm.POSITIVA_2D, dm.INFERIOR, "x", 10.0, 0.10, [5, 414, 5], [f])
    novas, cortadas, _av = fu.interromper([pos], _painel(), FURO, 0.025)
    assert cortadas[(dm.INFERIOR, "x")][0][0] == 9
    assert not [p for p in novas if p.trechos == [5, 414, 5]]


def test_painel_aceita_so_furo_retangular_longe_das_vigas():
    from types import SimpleNamespace

    from estructo.modelo import elementos as el
    vigas = [el.Viga(n, b=0.20, h=0.50, pontos=p) for n, p in
             (("V1", [(0, 0), (4, 0)]), ("V2", [(0, 5), (4, 5)]), ("V3", [(0, 0), (0, 5)]), ("V4", [(4, 0), (4, 5)]))]
    pav = SimpleNamespace(vigas=vigas, lajes=[])
    laje = el.Laje("L1", tipo="Maciça", contorno=[(0, 0), (4, 0), (4, 5), (0, 5)], espessura=0.10,
                   furos=[[(1.7, 2.2), (2.3, 2.2), (2.3, 2.8), (1.7, 2.8)]])
    pav.lajes.append(laje)
    with pytest.raises(pn.ErroPainel):
        pn.painel(None, pav, laje, lambda v: 0.03)              # sem `furos`: continua erro
    p = pn.painel(None, pav, laje, lambda v: 0.03, furos=laje.furos)
    assert p.furos == ((1.7, 2.2, 2.3, 2.8),)
    with pytest.raises(pn.ErroPainel, match="retangular"):
        pn.painel(None, pav, laje, lambda v: 0.03, furos=[[(1.7, 2.2), (2.3, 2.2), (2.0, 2.8)]])
    with pytest.raises(pn.ErroPainel, match="encostado"):
        pn.painel(None, pav, laje, lambda v: 0.03, furos=[[(0.12, 2.2), (0.5, 2.2), (0.5, 2.8), (0.12, 2.8)]])


# ---- caso completo: CT-25d pela grelha ----------------------------------------------------------------------------

def _ct25d():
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
    laje = el.Laje("L1", tipo="Maciça", contorno=_retangulo(0, 0, 4, 5), espessura=0.10,
                   furos=[_retangulo(*FURO)])
    laje.cargas += [el.CargaAplicada(valor=1.0), el.CargaAplicada(valor=2.0)]
    cob.lajes.append(laje)
    return proj, ed, cob


@pytest.fixture(scope="module")
def ct25d(padroes_antes_da_d2240_modulo):
    from estructo.lajes import processamento as lpr
    proj, ed, cob = _ct25d()
    res = lpr.processar_pavimento(proj, ed, cob.id)
    return proj, ed, cob, res


def test_ct25d_nenhuma_barra_atravessa_o_furo(ct25d):
    lp = next(iter(ct25d[3].lajes.values()))
    assert lp.erro is None and lp.painel.furos == (FURO,)
    c = 0.025
    for p in lp.armacao.posicoes:
        if p.papel == fu.PAPEL_REFORCO:
            continue
        for f in p.faixas:
            d = f.direcao or p.direcao
            k = 0 if d == "x" else 1
            a, b = sorted((f.eixo[0][k], f.eixo[-1][k]))
            u0, u1 = (FURO[0], FURO[2]) if d == "x" else (FURO[1], FURO[3])
            t0, t1 = (FURO[1], FURO[3]) if d == "x" else (FURO[0], FURO[2])
            if a < u1 + c and b > u0 - c:
                assert not [t for t in fu.posicoes_na_faixa(f) if t0 - c < t < t1 + c], (p.nome, f)


def test_ct25d_reforco_repoe_as_cortadas(ct25d):
    """Para cada face e direção, o reforço dos dois lados (n por lado × As,φ × 2) ≥ As das barras cortadas, que são as
    dos tocos de um lado (cada barra cortada vira um toco de cada lado)."""
    lp = next(iter(ct25d[3].lajes.values()))
    reforcos = [p for p in lp.armacao.posicoes if p.papel == fu.PAPEL_REFORCO]
    assert {(r.face, r.direcao) for r in reforcos} >= {(dm.INFERIOR, "x"), (dm.INFERIOR, "y")}
    for face, d in {(r.face, r.direcao) for r in reforcos}:
        as_ref = sum(f.quantidade * dm.area_barra(r.bitola) for r in reforcos if (r.face, r.direcao) == (face, d)
                     for f in r.faixas)
        assert as_ref >= 2 * 2 * dm.area_barra(min(r.bitola for r in reforcos if (r.face, r.direcao) == (face, d)))
    assert any("fora da dispensa da 13.2.5.2" in a for a in lp.avisos)


def test_ct25d_planta_com_reforco_e_chamadas_sem_espacamento(ct25d):
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    _proj, ed, cob, res = ct25d
    doc = ld.documento(ed, cob, list(res.lajes.values()), dm.INFERIOR)
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    reforcos = [f for f in ferros if getattr(f, "sem_espacamento", False) and not f.faixa_desenhada]
    assert len(reforcos) == 4                       # x e y, dos dois lados do furo
    caixas = []
    for f in reforcos:
        textos = fd.representacao(f, doc.escala, fd.FORMATO_LAJE).textos
        assert [t.texto for t in textos if "C/" in t.texto] == []
        assert len(textos) == 2                      # «3 N7 ø 10» / «C=160»
        caixas += [ld._caixa_do_texto(t, doc.escala / 1000.0) for t in textos]
    # cata-vento: as chamadas dos quatro reforços não se tocam
    for i, a in enumerate(caixas):
        for b in caixas[i + 1 + (i % 2 == 0):]:
            assert not ld._caixas_se_tocam(a, b)
