"""K.3d5c (D-1072): laje lisa nervurada com capitel, como o .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26). Oráculos à mão.

1. Peso próprio pelo volume de cada barra. Caso da grelha nervurada (tests/test_grelha_nervurada.py): laje de
   2,60 × 1,95 m, fôrma de 21 cm, intereixo 65 cm, vazio 60 cm embaixo e 56 em cima, capa 4 cm, dois vazios inteiros
   com centros em (0,975; 0,975) e (1,625; 0,975); linhas x = 0,65, 1,30, 1,95 e y = 0,65, 1,30, largura tributária
   0,65 m.
   - Volume de um vazio (prismatoide, h/6 · (A_inf + 4·A_meio + A_sup)): 0,21/6 · (0,60² + 4·0,58² + 0,56²) =
     0,035 · 2,0192 = 0,070672 m³; peso γ·V = 25 · 0,070672 = 1,7668 kN.
   - Base do vazio (a de baixo, 1 mm menor de cada lado, `somatorios._base_do_vazio`): x de 0,676 a 1,274 e y de
     0,676 a 1,274 (vazio 1); x de 1,326 a 1,924 (vazio 2).
   - Faixa de cada barra: a largura tributária centrada, até um intereixo (0,65; as nervuras x = 0,65 e y = 0,65 e
     1,30, junto das vigas, têm tributária de 0,875 de um lado só e ficam com ±0,325 como as outras). O vazio 1 é coberto pelas barras x = 0,65 e x = 1,30 de
     y = 0,65 a 1,30 (0,299 × 0,598 cada) e y = 0,65 e y = 1,30 de x = 0,65 a 1,30 (0,598 × 0,299 cada): quatro
     áreas iguais, 1,7668/4 = 0,44170 kN por barra. O vazio 2, do mesmo jeito, pelas barras x = 1,30 e 1,95 e
     y = 0,65 e 1,30 de x = 1,30 a 1,95.
   - Carga de cada barra: a laje como maciça (o PP do somatório mais os dois vazios, 2 · 1,7668 = 3,5336 kN, pela
     mesma área tributária corrigida da D-59) menos o peso dos vazios dela, por metro (barras de 0,65 m): −0,67954
     kN/m nas que tocam um vazio e −1,35908 kN/m na x = 1,30 de y = 0,65 a 1,30, entre os dois.
2. Pilar no meio da laje dentro do capitel (laje lisa nervurada de tests/test_laje_lisa_nervurada.py, P5 20 × 20 em
   (6; 5), capitel de 1,60 m): um apoio só, no centroide, com elos rígidos até as faces, e a ponta de 1 cm junto da
   face com a flexão do capitel (÷ 1,6) dividida também por 40 (G13): fator 1/(1,6 · 40) = 1/64, como a seção 10 do
   .GRE (4,822e-4/40 = 1,206e-5 m⁴, com 4,822e-4 = 0,343 · 0,30³/12/1,6).
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.cargas import somatorios as som
from tests.test_grelha_nervurada import _caso
from tests.test_grelha_pavimento import _no_em, _pontos

PESO_VAZIO = 25.0 * 0.21 / 6 * (0.60 ** 2 + 4 * 0.58 ** 2 + 0.56 ** 2)          # 1,7668 kN


def _pp_das_barras(s):
    barras = {b.id: b for b in s.barras if b.tipo == "grelha_laje"}
    saida = {}
    for c in s.cargas:
        if c.caso == "PP" and getattr(c, "barra_id", None) in barras:
            saida[_pontos(s, barras[c.barra_id])] = saida.get(_pontos(s, barras[c.barra_id]), 0.0) + c.q[2]
    return saida


def test_peso_dos_vazios_sai_das_barras_em_volta(monkeypatch):
    proj, ed, cob, _laje = _caso()
    s = grelha.gerar(proj, ed, cob.id, 1)
    novo = _pp_das_barras(cg.carregar_grelha(proj, ed, s, cob.id, 1))
    somar = som.somar

    def sem_vazios(*a, **k):                     # a distribuição de antes: o PP uniforme pela área tributária
        r = somar(*a, **k)
        r.vazios.clear()
        return r
    monkeypatch.setattr(som, "somar", sem_vazios)
    antigo = _pp_das_barras(cg.carregar_grelha(proj, ed, s, cob.id, 1))
    assert set(novo) == set(antigo)
    comp = {k: abs(k[1][0] - k[0][0]) + abs(k[1][1] - k[0][1]) for k in antigo}
    total = -sum(q * comp[k] for k, q in antigo.items())
    assert -sum(q * comp[k] for k, q in novo.items()) == pytest.approx(total, rel=1e-9)   # a resultante não muda
    um = PESO_VAZIO / 4 / 0.65                                                              # 0,67954 kN/m
    assert um == pytest.approx(0.67954, abs=1e-5)
    tocam = {((0.65, 0.65), (0.65, 1.3)): um, ((0.65, 0.65), (1.3, 0.65)): um, ((0.65, 1.3), (1.3, 1.3)): um,
             ((1.3, 0.65), (1.3, 1.3)): 2 * um,
             ((1.95, 0.65), (1.95, 1.3)): um, ((1.3, 0.65), (1.95, 0.65)): um, ((1.3, 1.3), (1.95, 1.3)): um}
    fator = (total + 2 * PESO_VAZIO) / total
    for k, q in antigo.items():
        chave = tuple(sorted(k))
        assert novo[k] == pytest.approx(q * fator + tocam.get(chave, 0.0), abs=1e-9), chave


def test_pilar_dentro_do_capitel_apoia_no_centroide():
    from tests.test_laje_lisa_nervurada import lisa
    proj, ed, cob = lisa()
    s = grelha.gerar(proj, ed, cob.id, 1)
    assert s.erros == []
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    (centro,) = _no_em(s, 6.0, 5.0)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p5.id]
    assert v.no == centro.id and v.restricoes == (False, False, True, False, False, False)
    elos = [b for b in s.barras if centro.id in (b.no_i, b.no_j)]
    assert {b.tipo for b in elos} == {"elo_rigido"} and len(elos) == 4
    (face,) = _no_em(s, 6.0, 5.1)
    (ponta,) = _no_em(s, 6.0, 5.11)
    (b,) = [b for b in s.barras if {b.no_i, b.no_j} == {face.id, ponta.id}]
    assert b.modificadores[0][1] == pytest.approx((1.0, 1 / 64, 1 / 64, 1 / 6))


def test_pilar_de_nervurada_sem_capitel_segue_com_g11():
    """Fora de capitel (caso não medido no TQS) o pilar continua com o apoio G11 por barra: mais de um apoio."""
    from tests.test_laje_lisa_nervurada import lisa
    proj, ed, cob = lisa()
    cob.lajes[0].nervura.capiteis = []
    s = grelha.gerar(proj, ed, cob.id, 1)
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    assert len([v for v in s.vinculos if v.origem[0].elemento_id == p5.id]) > 1


# --- K.3d5e (D-1073) -------------------------------------------------------------------------------------------------
# Laje lisa nervurada do L.10n4 (`lisa()`): fôrma ATEX 61/21 (intereixo 0,61, vazio 0,52 embaixo), vazio de referência
# em (0,51; 0,425); nervuras em x = 0,51 + 0,305 + k·0,61 (…, 5,695, 6,305, …) e y = 0,73 + k·0,61 (…, 3,78, 4,39,
# 5,00, 5,61, 6,22, …). Capitel de 6 ± 0,8 por 5 ± 0,8 (sem vazios embaixo); P5 20 × 20 em (6; 5); vigas 20 × 60 no
# contorno 12 × 10.


def test_linha_do_pilar_na_nervurada_fica_na_parte_macica():
    """Nenhuma nervura passa pelo P5 (x = 5,695 e 6,305 ficam fora da face 5,90–6,10): a linha x = 6,0 entra pelo
    pilar. Ela passa pelos centros dos vazios da coluna x = 6,0 (0,51 + 9 · 0,61), que ficam em y = 3,475 e 6,525
    (0,425 + 5 · 0,61 e + 10 · 0,61); as células deles, com meio intereixo em volta, vão de 3,17 a 3,78 e de 6,22 a
    6,83. Como no .GRE do TQS (linhas do capitel até as nervuras antes do primeiro vazio), a linha vai só de
    y = 3,78 a 6,22: não atravessa os vazios como nervura até a viga V1, e o P2 (6; 0) fica só com o apoio da viga."""
    from tests.test_laje_lisa_nervurada import lisa
    proj, ed, cob = lisa()
    s = grelha.gerar(proj, ed, cob.id, 1)
    ys = sorted({y for b in s.barras for (x0, y0), (x1, y1) in [_pontos(s, b)]
                 if abs(x0 - 6.0) < 1e-6 and abs(x1 - 6.0) < 1e-6 for y in (y0, y1)})
    assert ys[0] == pytest.approx(3.78) and ys[-1] == pytest.approx(6.22)
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    assert [v.origem[0].motivo for v in s.vinculos if v.origem[0].elemento_id == p2.id] == ["apoio_viga_grelha"]
