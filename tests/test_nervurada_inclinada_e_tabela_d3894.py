"""D-3894, D-3895 e D-3896 (VI.11j4): a nervura com a inércia do cadastro da fôrma e a faixa maciça de borda da nervurada de contorno
inclinado, como no TQS V25 (FOR0004M e FOR0005M.GRE da OBRA-6, só no material privado)."""
from types import SimpleNamespace as NS

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import formas_nervura as fn
from tests import test_grelha_nervurada_celulas_tqs_d1941 as d1941
from tests.test_grelha_pavimento import _direcao, _gerar


def test_ldf_le_as_inercias_do_iner():
    """«INER Ix Iy V» em cm⁴ e cm³. A Atex 610 N125 (55 538 cm⁴) aparece no .GRE do TQS com I = 5,554E-4 m⁴."""
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    from tests.test_importar_ldf import BASE, FATOR, TOPO
    com = TOPO.replace("LNY 6.00 DNY 60.00 LSY 10.00", "LNY 6.00 DNY 60.00 LSY 10.00 INER 55538.00 44000.00 50000.00")
    assert com != TOPO
    for texto, em_y, em_x in ((com, 5.5538e-4, 4.4e-4), (TOPO, 0.0, 0.0)):
        e, _avisos = edificio_de_ldf("Teste", [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR)),
                                               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))], 25.0)
        nerv = next(la for p in e.pavimentos for la in p.lajes if la.nome == "LT2").nervura
        assert (nerv.forma.inercia_y, nerv.forma.inercia_x) == pytest.approx((em_y, em_x), rel=1e-9)
        assert fn.inercia_da_tabela(nerv.forma, "y", nerv.capa) == pytest.approx(em_y, rel=1e-9)
        assert fn.inercia_da_tabela(nerv.forma, "y", nerv.capa + 0.01) == 0.0         # a tabela vale para uma capa só


def test_forma_com_inercia_negativa_e_recusada():
    forma = fn.FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56, inercia_x=-1.0)
    assert any("inércia" in e for e in fn.validar_forma(forma))


@pytest.mark.parametrize("ligado", [1.0, 0.0])
def test_nervura_usa_a_inercia_da_tabela_por_direcao(ligado):
    proj, ed, cob = d1941._caso()
    forma = cob.lajes[0].nervura.forma
    forma.inercia_x, forma.inercia_y, forma.capa_inercia = 4.0e-4, 6.0e-4, 0.04
    proj.criterios.append(Criterio("grelha_inercia_nervura_tabela", ligado, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    secoes = {q.id: q for q in s.secoes}
    geometrica = fn.secao_da_nervura(forma, "x", 0.04).inercia
    achadas = {"x": set(), "y": set()}
    for b in s.barras:
        if b.tipo == "grelha_laje" and secoes[b.secao_id].forma == "T_nervura":
            achadas[_direcao(s, b)].add(round(secoes[b.secao_id].iy, 9))
    esperadas = {"x": 4.0e-4, "y": 6.0e-4} if ligado else {"x": geometrica, "y": geometrica}
    assert achadas == {d: {round(i, 9)} for d, i in esperadas.items()}


def test_extremos_da_laje_inclinada_entre_as_vigas():
    """Trapézio (0; 0), (4; 0), (4; 3), (0; 2) com vigas de 20 cm nos lados. À mão: x de 0,10 a 3,90 e y de 0,10 até a face da viga
    inclinada em x = 3,90: 2 + 0,25·3,90 − 0,10·√(1 + 0,25²) = 2,8719. A quina para dentro da viga, sem largura, não conta."""
    m = 0.10 * (1 + 0.25 ** 2) ** 0.5
    faixas = [[(0.0, -0.1), (4.0, -0.1), (4.0, 0.1), (0.0, 0.1)], [(-0.1, 0.0), (0.1, 0.0), (0.1, 2.2), (-0.1, 2.2)],
              [(3.9, 0.0), (4.1, 0.0), (4.1, 3.2), (3.9, 3.2)],
              [(-0.2, 1.95 - m), (4.2, 3.05 - m), (4.2, 3.05 + m), (-0.2, 1.95 + m)]]
    g = NS(faixas=[(None, None, None, [f]) for f in faixas], _nerv={"bases": [(1.0, 1.5, 1.0, 1.5)]})
    contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (2.0, 2.5), (2.0, 2.45), (2.0, 2.5), (0.0, 2.0)]
    assert grelha._Gerador._extremos_entre_vigas(g, contorno) == pytest.approx((0.10, 0.10, 3.90, 2.8719), abs=2e-3)


def test_cubeta_que_nao_cabe_na_faixa_de_borda_nao_da_linha():
    """D-3896: no caso da D-1941 a faixa de baixo vai da face, y = 0,10, à nervura em 0,65; a cubeta média (0,58) centrada em 0,325 iria de
    0,035 a 0,615 e não cabe: sem a linha x = 1,625 ali. Com vigas de 6 cm (face em 0,03) ela cabe e a linha fica."""
    for b, linha in ((0.20, False), (0.06, True)):
        proj, ed, cob = d1941._caso()
        proj.criterios = [c for c in proj.criterios if c.chave != "grelha_nervurada_celula_inteira_na_borda"]
        for v in cob.vigas:
            v.b = b
        assert any(q[0] < 0.6 for q in d1941._barras(_gerar(proj, ed, cob), "y", 1.625)) == linha
