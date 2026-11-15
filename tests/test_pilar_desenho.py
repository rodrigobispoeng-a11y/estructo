"""U.13c: desenho da armação do pilar no modelo da prancha do escritório (`aplicacoes.pilar_desenho`).

Oráculo: o arranjo da prancha-modelo (pilar 30 × 14, c = 2,5 cm, 4 φ10, estribo φ5 c/12, lances de 335, 315 e 190 cm
com 80 cm de prolongamento), com a armação refeita à mão (U.13a), e arranque com 35 cm de embutimento:
- arranque N1: 35 + 40 = 75 cm; estribos N2 (C = 85, teste do U.13a); longitudinais N3 = 375, N4 = 355, N5 = 270;
- estribos: emenda no pé dos três lances (a do TER com o arranque), 8 no traspasse a cada 6,7 cm (U.13a) e o resto
  a cada 12: TER ⌈(335 − 40)/12 = 24,6⌉ = 25; COB1 ⌈275/12 = 22,9⌉ = 23; COB2 ⌈(270 − 40)/12 = 19,2⌉ = 20;
  total 3·8 + 25 + 23 + 20 = 92;
- textos: título "P39 Lances 1 - 3", níveis SUB, TER, COB1 e COB2, pés-direitos 335, 315 e 190, as seções
  "4 N3 ø 10", "4 N4 ø 10" e "4 N5 ø 10", as medidas internas do estribo 25 e 9 e as escalas 1:25 e 1:50.
"""
import pytest

from estructo.aplicacoes import pilar_desenho as pdz
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.pilares import armacao as ar


def _lances(n=4):
    return [ar.LanceArmacao("TER", 0.00, 3.35, 0.30, 0.14, n, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB1", 3.35, 6.50, 0.30, 0.14, n, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB2", 6.50, 8.40, 0.30, 0.14, n, 10.0, 5.0, 0.12)]


def _doc():
    ls = _lances()
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    return ls, arm, pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025, embutimento_arranque=0.35)


def _ferros(doc):
    return [o.ferro for o in doc.objetos if o.ferro is not None]


def test_chamadas_e_textos_a_mao():
    _ls, _arm, doc = _doc()
    chamadas = sorted(fdz.texto_chamada(f, formato=fdz.FORMATO_ESCRITORIO) for f in _ferros(doc))
    assert chamadas == sorted([
        "4 N1 ø 10 C=75", "4 N3 ø 10 C=375", "4 N4 ø 10 C=355", "4 N5 ø 10 C=270",
        "8 N2 ø 5 C/6.7 C=85", "8 N2 ø 5 C/6.7 C=85", "8 N2 ø 5 C/6.7 C=85",
        "25 N2 ø 5 C/12 C=85", "23 N2 ø 5 C/12 C=85", "20 N2 ø 5 C/12 C=85"])
    textos = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    assert {"P39 Lances 1 - 3", "SUB", "TER", "COB1", "COB2", "335", "315", "190", "4 N3 ø 10", "4 N4 ø 10",
            "4 N5 ø 10", "25", "9", "1:25", "1:50"} <= textos
    cotas = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None
                   and o.anotacao.tipo == "Cota alinhada")
    assert cotas == ["14", "14", "14", "30", "30", "30"]


def test_elevacao_nas_cotas_do_edificio():
    """Barras em pé do nível de baixo até o topo mais o traspasse (TER: 0 → 3,75 m), arranque de −0,35 a +0,40 m,
    lances vizinhos afastados 2 mm de papel (0,10 m em 1:50); COB1 de 3,35 a 3,35 + 3,55 = 6,90 m; faixa da emenda do COB1 de 3,35 a 3,75 m com 8
    estribos a 6,7 cm e a do resto até o nível de cima com 23 a 12 cm; no último lance, até o topo da barra (9,20 m)."""
    _ls, _arm, doc = _doc()
    retos = {f.marca: f for f in _ferros(doc) if f.tipo == "reto"}
    assert [tuple(p) for p in retos[3].pontos] == [pytest.approx((5.05 - 0.10, 0.0)), pytest.approx((4.95, 3.75))]
    assert retos[4].pontos[0] == pytest.approx((5.05, 3.35)) and retos[4].pontos[1][1] == pytest.approx(3.35 + 3.55)
    assert retos[1].pontos[0][1] == pytest.approx(-0.35) and retos[1].pontos[1][1] == pytest.approx(0.40)
    faixas = sorted((f.faixa[0][1], f.faixa[1][1], f.faixa[2], f.faixa[3]) for f in _ferros(doc) if f.faixa)
    assert faixas == [pytest.approx(v) for v in [
        (0.0, 0.40, 0.067, 8), (0.40, 3.35, 0.12, 25), (3.35, 3.75, 0.067, 8), (3.75, 6.50, 0.12, 23),
        (6.50, 6.90, 0.067, 8), (6.90, 9.20, 0.12, 20)]]
    linhas = {round(o.primitiva.pontos[0][1], 6) for o in doc.objetos
              if o.nivel == pdz.N_NIVEL and o.primitiva is not None and o.primitiva.tipo == "Linha"}
    assert linhas == {0.0, 3.35, 6.5, 8.4}


def test_tabela_geral_sai_dos_ferros():
    _ls, arm, doc = _doc()
    pos = {p.marca: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in rf.posicoes(doc, "P39")}
    assert pos == {p.numero: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in arm.posicoes}
    assert pos[2] == (92, 85, 5.0)
    assert dd.validar(doc) == []
    assert {o.nivel for o in doc.objetos} <= {n for n, _ in pdz.NIVEIS}
    assert doc.tipo == "armadura_pilar" and doc.aplicacao["formato"] == fdz.FORMATO_ESCRITORIO


def test_secao_com_as_barras_do_arranjo():
    """6 barras (3 por face em x, 2 em y): na seção 1:25 (medidas × 2), os eixos a c + φt + φ/2 = 3,5 cm das faces,
    7 cm no desenho: x de 0,07 a 0,53 m (0,60 − 0,07) com a do meio em 0,30; sem o arranjo, recusa."""
    ls = _lances(6)
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    with pytest.raises(ValueError, match="arranjo"):
        pdz.documento("P1", ls, arm, nivel_base="SUB", cobrimento=0.025)
    doc = pdz.documento("P1", ls, arm, nivel_base="SUB", cobrimento=0.025, arranjos=[(3, 2)] * 3)
    xs = sorted({round(o.primitiva.pontos[0][0], 6) for o in doc.objetos
                 if o.nivel == pdz.N_BARRA_CORTE and o.primitiva is not None})
    assert xs == pytest.approx([0.07, 0.30, 0.53])
    assert sum(1 for o in doc.objetos if o.nivel == pdz.N_BARRA_CORTE) == 18


def test_exporta_dxf():
    from estructo.desenho import dxf_documento as dx
    _ls, _arm, doc = _doc()
    dxf, _rel = dx.exportar(doc)
    textos = [e.dxf.text for e in dxf.modelspace() if e.dxftype() == "TEXT"]
    assert "4 N3 ø 10 C=375" in textos and "P39 Lances 1 - 3" in textos and "25 N2 C/12" in textos
