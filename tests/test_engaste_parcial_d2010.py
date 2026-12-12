"""D-2010 (11/12/2026, VI.10d8h, OBRA-4): engaste parcial do TQS na ponta da viga («ARE ENG f» na ponta inicial, «ARD ENG
f» na final, no eixo do LDF) como mola de giro na flexão vertical, K = f/(1 − f)·3·E·I/L, L o vão deformável da viga.

Oráculo do TQS: pórtico do TQS V26 da OBRA-4 (ESPACIAL/FOR0001.POR/.RSX, pasta privada). Na barra 2505 (V312 no P9,
19/50, I = 0,001101 m⁴, E = 3 506 000 tf/m², «ENG 0.50», vão 4,10 m no .POR) o giro da seção na ponta (pelos momentos
e deslocamentos do .RSX no caso de vento X) difere do giro do nó, e M/(giro do nó − giro da seção) = 2 824,5 tf·m/rad
= 3·E·I/L = 3 × 3 506 000 × 0,001101 / 4,10. Nas barras sem o vínculo a seção gira com o nó.

Fórmula de livro: fator de fixidez r = 1/(1 + 3EI/(K·L)) (Monforton e Wu, J. Struct. Div. ASCE 89 (ST6), 1963;
McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., seção 13.3) → K = r/(1 − r)·3EI/L.

Oráculo à mão: barra de L = 4 m ao longo de X, engastada em j; o nó i só gira em torno de Y, com momento M0 = 10 kN·m.
A mola em série com a barra (rigidez 4EI/L no giro da ponta com a outra engastada): θ = M0·(L/(4EI) + 1/K).
- sem vínculo: θ = M0·L/(4EI);
- f = 0,5, vão 4 m: K = 3EI/4 → θ = M0·(1 + 4/3)·L/(4EI) = M0·(7/3)·L/(4EI);
- f = 0,75, vão 5 m: K = 3 × 3EI/5 = 9EI/5 → θ = M0·(L/(4EI) + 5/(9EI)).
O solver condensa a mola dentro do elemento (o giro da ponta da barra é um GL interno, como as liberações): resultado
exato, tolerância de arredondamento.
"""
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss

ENGASTE = (True,) * 6
SO_RY = (True, True, True, True, False, True)
M0 = 10.0
L = 4.0
I = 1e-3


def _org(ident, motivo):
    return (ct.OrigemAnalitica(f"E-{ident}", 1, motivo, None, 1, 1, "teste"),)


def _giro(fixidez_i=(), fixidez_j=(), livre_a=SO_RY, carga=((0.0, 0.0, 0.0), (0.0, M0, 0.0)), gl=4):
    nos = [ct.NoAnalitico(n, x, 0.0, 0.0, ct.TODOS_GL, "1", "P", 1, _org(n, "no")) for n, x in (("A", 0.0), ("B", L))]
    barra = ct.BarraAnalitica("B1", "portico", "A", "B", (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli", (False,) * 6,
                              (False,) * 6, None, None, None, None, (("ELS", (1.0, 1.0, 1.0, 1.0)),), "Viga",
                              _org("B1", "barra"), fixidez_i=fixidez_i, fixidez_j=fixidez_j)
    vinc = (ct.Vinculo("VA", "A", livre_a, (), "", False, _org("VA", "apoio")),
            ct.Vinculo("VB", "B", ENGASTE, (), "", False, _org("VB", "apoio")))
    snap = ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(nos), (barra,),
                               (ct.SecaoAnalitica("S", "Retangular", 0.1, I, I, 0.0, 0.0, I, False, ()),),
                               (ct.MaterialAnalitico("M", 30.0),), (), vinc, (ct.ConjuntoRigidez("ELS", "teste"),), (),
                               casos=(ct.CasoAnalise("C", "ELS"),),
                               cargas_nodais=(ct.CargaNodal("N1", "C", "A", *carga,
                                                            _org("N1", "carga")),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "C")
    return r.deslocamentos["A"][gl]


def _ei():
    e, _g = ss.modulos(30.0)
    return e * I


def test_sem_vinculo_4ei_l():
    assert _giro() == pytest.approx(M0 * L / (4 * _ei()), rel=1e-9)


def test_fator_meio_k_3ei_l():
    assert _giro((0.5, 4.0)) == pytest.approx(M0 * (7 / 3) * L / (4 * _ei()), rel=1e-9)


def test_fator_075_vao_5():
    assert _giro((0.75, 5.0)) == pytest.approx(M0 * (L / (4 * _ei()) + 5 / (9 * _ei())), rel=1e-9)


def test_balanco_com_mola_no_engaste():
    """Balanço de 4 m (ponta A livre, B engastada com «ARD ENG 0.5», vão 4 m), P = 10 kN para baixo na ponta: os GL
    de translação livres (sem pivô quase nulo) e δ = P·L³/(3EI) + P·L·L/K, K = 3EI/4 → δ = P·L³/(3EI)·(1 + 4)."""
    livre = (False,) * 6
    d = _giro(fixidez_j=(0.5, 4.0), livre_a=livre, carga=((0.0, 0.0, -10.0), (0.0, 0.0, 0.0)), gl=2)
    assert d == pytest.approx(-10.0 * L ** 3 / (3 * _ei()) - 10.0 * L * L / (3 * _ei() / 4.0), rel=1e-9)


def test_hash_igual_sem_vinculo():
    """Barra sem o vínculo: o mesmo texto canônico (e hash) de antes do campo novo."""
    b = ct.BarraAnalitica("B1", "portico", "A", "B", (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli", (False,) * 6, (False,) * 6,
                          None, None, None, None, (), "Viga", _org("B1", "barra"))
    assert "fixidez" not in ct._texto_do_item("barras", b)


# --- da importação do LDF às barras do pórtico ----------------------------------------------------------------------

def test_ldf_are_eng_vira_fixidez_da_ponta():
    """«VX EIXO 1N ARE ENG 0.50 3N 2N ARD ENG 0.75»: o fator vai para a ponta inicial e para a final da viga, e o aviso
    diz que é mola de giro no pórtico (antes: «não modelada», D-1264)."""
    from test_importar_ldf import _ldf, _plantas

    from estructo.tqs.importar_ldf import edificio_de_ldf
    t = _ldf("", "", "  VX EIXO 1N ARE ENG 0.50 3N 2N ARD ENG 0.75\n", "  VX S1 15.0/40.0 S2 15.0/40.0\n")
    e, avisos = edificio_de_ldf("T", _plantas(t), 25.0)
    (vx,) = e.pavimentos[0].vigas
    assert (vx.fixidez_inicio, vx.fixidez_fim) == (0.5, 0.75)
    assert any("engaste parcial" in a and "D-2010" in a for a in avisos)
    assert not any("não modelada" in a for a in avisos)


def _portico(fixidez_inicio=0.0, criterio=None):
    """P1 em x = 0, P2 em x = 3, P3 em x = 7 (25 × 25), V1 14/40 contínua P1 → P2 → P3 na cobertura."""
    from test_grelha_pavimento import _pilar

    from estructo.analitico import cargas, portico
    from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    if criterio is not None:
        proj.criterios.append(Criterio("portico_engaste_parcial", criterio, "edifício", ed.id))
    fund, cob = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 3.0), ("P3", 7.0)):
        _pilar(ed, nome, x, 0.0, fund, fund, b=0.25, h=0.25)
    cob.vigas.append(el.Viga("V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (3.0, 0.0), (7.0, 0.0)],
                             fixidez_inicio=fixidez_inicio))
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert p.erros == []
    nos = {n.id: n for n in p.nos}
    return [(min(nos[b.no_i].x, nos[b.no_j].x), b) for b in p.barras if b.origem[0].motivo == "trecho_viga"]


def test_portico_poe_a_mola_so_na_ponta_inicial_com_o_vao_ate_o_apoio():
    """A fixidez vai só na barra que toca o P1, com o vão deformável até o P2 (o .POR guarda o vão até o próximo apoio:
    4,10 m na V312 da OBRA-4); as barras depois do P2 ficam sem."""
    barras = _portico(0.5)
    com = [(x0, b) for x0, b in barras if b.fixidez_i or b.fixidez_j]
    assert len(com) == 1
    x0, b = com[0]
    assert x0 == pytest.approx(0.0, abs=0.2)
    f, vao = b.fixidez_i or b.fixidez_j
    assert f == pytest.approx(0.5)
    assert 2.5 < vao <= 3.0 + 1e-9                      # entre as faces/eixos do P1 e do P2, nunca além do P2


def test_criterio_desligado_e_viga_sem_vinculo():
    assert not any(b.fixidez_i or b.fixidez_j for _, b in _portico(0.5, criterio=0.0))
    assert not any(b.fixidez_i or b.fixidez_j for _, b in _portico(0.0))
