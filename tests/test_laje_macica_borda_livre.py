"""L.10n7b (29/11/2026, D-507): laje maciça com borda livre (NBR 6118:2023, 20.2 e figura 20.1), no padrão da lisa
nervurada (L.10n5, D-504 itens 9 e 10). Oráculos à mão, sem o código do Estructo.

Caso: laje 4,0 × 5,1 m, h = 12 cm, vigas 20 × 50 nos lados y0, x0 e x1, o lado y1 (y = 5,1, rente à face de fora dos
pilares de cima) sem viga (borda livre);
C30, CA-50, cobrimento da laje 2,5 cm, da viga 3,0 cm.

1. Painel: y1 vira apoio livre (b = 0, a ponta da barra a 2,5 cm da borda); sem negativo de borda em y1.
2. U da borda (perpendicular a ela, em y): perna h − 2c = 12 − 5 = 7 cm; abas ≥ 2h = 24 cm e ≥ ℓb (9.4.2.4): para o
   ø 5 do positivo em y, fctd = 0,7·0,3·30^(2/3)/1,4 = 1,4481 MPa, fbd = 2,25·1·1·1,4481 = 3,2582 MPa,
   ℓb = (5/4)·(500/1,15)/3,2582 = 166,8 mm ≥ 25ø = 125 mm → aba = máx(24; 16,7) = 24 cm. A barra fica de y = 5,1 −
   0,025 − 0,24 = 4,835 a 5,075 m; C = 24 + 7 + 24 = 55 cm.
3. Distribuição do U: o espaçamento do positivo em y (0,10 m, ≤ 2h e ≤ 20 cm, 20.1), entre as faces das vigas x0 e x1
   (0,10 a 3,90 m): 1ª a 0,15, última a 3,85, (3,85 − 0,15)/0,10 + 1 = 38 barras.
4. Barras dos cantos do U: 2, ao longo da borda (y = 5,075), ø 5, de −(0,10 − 0,03) = −0,07 a 4,0 + 0,07 = 4,07 m:
   C = 414 cm.

Premissa da entrada: ø 5 c/10 no positivo em y. Desde a D-1030 (#829, 30/11/2026) o padrão só aceita ø 5 a partir de c/15
(`lajes_phi5_espacamento_minimo`); os oráculos acima fixam esse critério em 0 para manter o ø 5 c/10. Com o padrão,
`test_u_com_o_criterio_padrao_do_phi5` confere o U com o ø 6,3 c/15 do positivo.
"""
from __future__ import annotations

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as lpr
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_fatia_laje_nervurada import _retangulo
from tests.test_grelha_pavimento import _pilar

# D-2324: os oráculos daqui foram escritos com a carga da laje pela largura tributária (D-59)
pytestmark = pytest.mark.usefixtures("carga_laje_tributaria_antes_d2324")


def tres_lados(lx=4.0, ly=5.0, h=0.12):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate([(0, 0), (lx, 0), (0, ly), (lx, ly)]):
        _pilar(ed, f"P{i + 1}", x, y, fund, fund)
    # a borda livre rente à face de fora dos pilares de cima (y = ly + 0,10), as vigas dos lados até ela
    for nome, pts in (("V1", [(0, 0), (lx, 0)]), ("V2", [(0, 0), (0, ly + 0.1)]), ("V3", [(lx, 0), (lx, ly + 0.1)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    laje = el.Laje("L1", tipo="Maciça", contorno=_retangulo(0, 0, lx, ly + 0.1), espessura=h)
    laje.cargas.append(el.CargaAplicada(valor=3.0, descricao="revestimento"))
    cob.lajes.append(laje)
    return proj, ed, cob


def _processar(proj, ed, cob, **valores):
    """Processa a cobertura com os critérios dados no lugar dos efetivos (ø 5 c/10 permitido salvo se dito)."""
    import dataclasses

    from estructo import criterios as cr
    valores = {"lajes_phi5_espacamento_minimo": 0.0, **valores}
    original = cr.valor_efetivo

    def valor(chave, *a, **kw):
        v = original(chave, *a, **kw)
        return dataclasses.replace(v, valor=valores[chave]) if chave in valores else v
    cr.valor_efetivo = valor
    try:
        return lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    finally:
        cr.valor_efetivo = original


@pytest.fixture(scope="module")
def processada():
    proj, ed, cob = tres_lados()
    return proj, ed, cob, _processar(proj, ed, cob)


def test_painel_com_borda_livre_sem_negativo(processada):
    lp = processada[3]
    assert lp.erro is None
    assert lp.painel.apoios["y1"].livre and lp.painel.apoios["y1"].b == 0.0
    assert not [c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA and c.lado == "y1"]
    assert {c.lado for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA} == {"y0", "x0", "x1"}
    assert not any("eixo da viga  (20.1)" in a for a in lp.avisos)


@pytest.mark.norma("NBR 6118", "20.2")
def test_u_da_borda_livre_a_mao(processada):
    lp = processada[3]
    u = next(p for p in lp.armacao.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE)
    pos_y = next(c for c in lp.dimensionamento.camadas if c.face == dm.INFERIOR and c.direcao == "y")
    assert (u.direcao, u.face, u.bitola, u.espacamento) == ("y", dm.SUPERIOR, pos_y.bitola, pos_y.espacamento)
    assert pos_y.bitola == 5.0 and pos_y.espacamento == pytest.approx(0.10)
    assert u.trechos == [0, 24, 7] and u.retornos == (0, 24) and u.comprimento_cm == 55
    (a, b) = (u.faixas[0].eixo[0][1], u.faixas[0].eixo[1][1])
    assert (a, b) == pytest.approx((4.835, 5.075))
    assert u.quantidade == 38


@pytest.mark.norma("NBR 6118", "20.2")
def test_barras_nos_cantos_do_u(processada):
    lp = processada[3]
    bb = next(p for p in lp.armacao.posicoes if p.papel == am.PAPEL_BORDA_LIVRE)
    assert (bb.direcao, bb.bitola, bb.quantidade) == ("x", 5.0, 2)
    assert bb.trechos == [0, 414, 0]
    (p0, p1) = bb.faixas[0].eixo
    assert p0 == pytest.approx((-0.07, 5.075)) and p1 == pytest.approx((4.07, 5.075))


def test_retorno_segue_o_criterio():
    """Critério `lajes_borda_livre_retorno` = 3: aba = 3·12 = 36 cm."""
    proj, ed, cob = tres_lados()
    lp = _processar(proj, ed, cob, lajes_borda_livre_retorno=3.0)
    u = next(p for p in lp.armacao.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE)
    assert u.trechos == [0, 36, 7] and u.retornos == (0, 36)


def test_u_com_o_criterio_padrao_do_phi5():
    """Critério padrão da D-1030 (ø 5 só a partir de c/15): o positivo em y sai ø 6,3 c/15 e o U o acompanha. ℓb do
    ø 6,3 = (6,3/4)·(500/1,15)/3,2582 = 210,2 mm (ℓb do ø 5 do item 2 × 6,3/5) ≥ 25ø = 157,5 mm → aba = máx(24; 21,0)
    = 24 cm; C = 24 + 7 + 24 = 55 cm, s = 0,15 (≤ 2h = 0,24 e ≤ 0,20)."""
    proj, ed, cob = tres_lados()
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    pos_y = next(c for c in lp.dimensionamento.camadas if c.face == dm.INFERIOR and c.direcao == "y")
    assert (pos_y.bitola, pos_y.espacamento) == (6.3, pytest.approx(0.15))
    u = next(p for p in lp.armacao.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE)
    assert u.bitola == 6.3 and u.espacamento == pytest.approx(0.15)
    assert u.trechos == [0, 24, 7] and u.retornos == (0, 24) and u.comprimento_cm == 55


def test_planta_negativa_tem_o_detalhe_da_borda_livre(processada):
    """Como na lisa nervurada (L.10n5): as barras dos cantos só na relação e o detalhe «BORDA LIVRE» abaixo da planta,
    com «2 N.. ø 5 C=414» e o U que elas acompanham."""
    from estructo.aplicacoes import laje_desenho as ld
    _proj, ed, cob, lp = processada
    doc = ld.documento(ed, cob, [lp], dm.SUPERIOR)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert ld.TITULO_BORDA_LIVRE in textos
    bordas = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.so_relacao]
    assert bordas and all(f.quantidade == 2 for f in bordas)
    assert any(t == f"2 N{bordas[0].marca} ø 5 C=414" for t in textos)
    assert any(t.endswith("(U)") for t in textos)


def test_planta_sem_medidas_do_u_e_chamada_fora_da_laje(processada):
    """O U curto não leva as medidas na planta (ficam no detalhe) e a chamada vai além da borda livre (y > 5,1)."""
    from estructo.aplicacoes import laje_desenho as ld
    _proj, ed, cob, lp = processada
    doc = ld.documento(ed, cob, [lp], dm.SUPERIOR)
    u = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.comprimento_cm == 55)
    assert u.medidas_na_planta is False
    assert u.chamada_externa is not None and u.chamada_externa[1] > 5.1
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert textos.count("24") == 2                       # só as duas abas do detalhe típico
