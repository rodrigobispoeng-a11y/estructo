"""VI.11e6e (D-3020 e D-3021): altura útil e taxa da punção da laje lisa. Oráculo: o desenho da punção do TQS no EST-OP-LAJES-PUN (laje de 22 cm,
cobrimento de 2,5 cm: «d=18.5cm» nos 36 pilares) e o PRJ-0001.INL dele e do EST-TESTE-SEM-PERDA (cobrimento → centro da armadura: 2,50 → 3,50
e 3,00 → 4,00 cm); a contagem das barras, à mão."""
from __future__ import annotations

from types import SimpleNamespace as Obj

import pytest

from estructo.lajes import dimensionamento as ldm
from estructo.modelo import Criterio
from estructo.puncao import do_modelo as dm
from estructo.puncao.calcpunc import parametros as pm
from tools import obra_padrao_puncao_tqs as obra


@pytest.mark.parametrize("h, cobrimento, d", [(22.0, 2.5, 18.5), (60.0, 2.5, 56.5), (20.0, 3.0, 16.0)])
def test_altura_util_do_tqs(h, cobrimento, d):
    assert dm.altura_util_tqs(h, cobrimento) == pytest.approx(d)


@pytest.fixture(scope="module")
def piso1(lajes_padrao_tqs_d2463):
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    return proj, ed, pav, {p.nome: p for p in dm.processar_pavimento(proj, ed, pav.id)[0]}


def test_o_modelo_usa_o_d_do_tqs_em_todos_os_pilares(piso1):
    _proj, _ed, _pav, feitos = piso1
    assert len(feitos) == 12
    for p in feitos.values():
        assert (p.entrada.laje.dx, p.entrada.laje.dy) == pytest.approx((18.5, 18.5))
        assert any("D-3020" in a for a in p.avisos)


@pytest.mark.parametrize("nome, linhas", [("P3", 3), ("P11", 3)])
def test_circulares_com_as_linhas_do_tqs(piso1, nome, linhas):
    """ARC0003.DWG do TQS: P3 «3x3 ø 6.3» e P11 «4x3 ø 6.3», três linhas por alinhamento."""
    assert piso1[3][nome].resultado.armadura.n_linhas == linhas


def test_o_criterio_volta_a_camada_real(piso1):
    proj, ed, pav, _feitos = piso1
    c = [Criterio("puncao_altura_util_tqs", False, "edifício", ed.id),
         # as bitolas da conta à mão são as do negativo pela grelha (pelo pórtico, D-3944, a maior em x é ø12,5)
         Criterio("lajes_esforcos_do_portico", False, "edifício", ed.id)]
    proj.criterios += c
    try:
        p = next(x for x in dm.processar_pavimento(proj, ed, pav.id)[0] if x.nome == "P4")
    finally:
        for x in c:
            proj.criterios.remove(x)
    # à mão, estribo ø8 e barras ø8 em x: dx = 22 − 2,5 − 0,8 − 0,4 = 18,3 cm; a maior bitola contada em x é ø10: 18,2 cm
    assert p.entrada.laje.dx == pytest.approx(18.2) and p.entrada.laje.dy < p.entrada.laje.dx
    assert not any("D-3020" in a for a in p.avisos)


def _faixa(direcao, ao_longo, t0, t1, n, bitola, espacamento, papel=ldm.NEGATIVA_PILAR):
    a, b = ao_longo
    pontos = ((lambda u, t: (u, t)) if direcao == "x" else (lambda u, t: (t, u)))
    f = Obj(eixo=[pontos(a, t0), pontos(b, t0)], inicio=pontos(a, t0), fim=pontos(a, t1), quantidade=n, direcao=direcao, chave="")
    return Obj(face=ldm.SUPERIOR, por_nervura=False, papel=papel, espacamento=espacamento, bitola=bitola, direcao=direcao, faixas=[f])


CAIXA, LIMITES = (4.8, 5.2, 0.0, 0.4), (0.0, 10.0, 0.0, 10.0)          # pilar 40 × 40 com a face no bordo y = 0


def test_a_barra_que_acaba_no_bordo_conta_na_taxa():
    """Barras em y de 0,025 a 2,40 m, ø10 c/10 de x = 4,00 a 6,00. Faixa: 40 + 2·3·20 = 160 cm (4,20 a 5,80) → 17 barras;
    ρ = 17·0,7854/(160·20) = 0,417 %. No bordo com laje vizinha a barra não passa dos 3d do outro lado: taxa mínima."""
    pos = [_faixa("y", (0.025, 2.40), 4.0, 6.0, 21, 10.0, 0.10)]
    no_bordo = dm.taxa_na_direcao(pos, "y", CAIXA, 0.20, LIMITES, lambda f: 20.0, 0.0015, (True, True, True, True))
    assert no_bordo.barras == 17
    assert no_bordo.rho == pytest.approx(17 * pm.area_barra(10.0) / (160.0 * 20.0)) == pytest.approx(0.00417, abs=1e-5)
    divisa = dm.taxa_na_direcao(pos, "y", CAIXA, 0.20, LIMITES, lambda f: 20.0, 0.0015, (True, True, False, True))
    assert divisa.barras == 0 and divisa.rho == 0.0015
    # a barra que para antes do bordo (0,10 m) não conta
    curta = [_faixa("y", (0.10, 2.40), 4.0, 6.0, 21, 10.0, 0.10)]
    assert dm.taxa_na_direcao(curta, "y", CAIXA, 0.20, LIMITES, lambda f: 20.0, 0.0015, (True,) * 4).barras == 0


def test_faixas_sobrepostas_contam_uma_vez():
    """ø8 c/10 (de outro pilar, desalinhado) sobre ø10 c/10 no mesmo trecho: só as 17 ø10. Fora do trecho comum as duas contam:
    ø10 de 4,20 a 5,00 (9 barras) e ø8 de 4,20 a 5,80 (17, das quais 9 no trecho comum): 9 ø10 + 8 ø8."""
    y = (0.025, 2.40)
    juntas = [_faixa("y", y, 4.2, 5.8, 17, 8.0, 0.10), _faixa("y", y, 4.2, 5.8, 17, 10.0, 0.10)]
    t = dm.taxa_na_direcao(juntas, "y", CAIXA, 0.20, LIMITES, lambda f: 20.0, 0.0015, (True,) * 4)
    assert t.barras == 17 and t.area == pytest.approx(17 * pm.area_barra(10.0))
    parte = [_faixa("y", y, 4.2, 5.8, 17, 8.0, 0.10), _faixa("y", y, 4.2, 5.0, 9, 10.0, 0.10)]
    t = dm.taxa_na_direcao(parte, "y", CAIXA, 0.20, LIMITES, lambda f: 20.0, 0.0015, (True,) * 4)
    assert t.barras == 17 and t.area == pytest.approx(9 * pm.area_barra(10.0) + 8 * pm.area_barra(8.0))


def test_bordo_livre_e_divisa_com_a_laje_vizinha():
    def laje(x0, y0, x1, y1):
        return Obj(contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    pav = Obj(lajes=[laje(0, 0, 10, 10), laje(10, 0, 20, 10)])
    assert dm._bordos_livres(pav, LIMITES, (9.8, 0.2)) == (True, False, True, True)


def test_taxa_pelo_aco_necessario_na_largura_da_faixa():
    """D-3945, à mão: faixa de referência x de 4,8 − 0,6 a 5,2 + 0,6 = 1,60 m. Uma faixa de 4,0 a 5,0 m pede 6 cm²/m e outra, de 4,8 a 6,0 m, pede 4:
    a de mais aço vale no trecho comum. ΣAs = 6·(5,0 − 4,2) + 4·(5,8 − 5,0) = 8,0 cm²; ρ = 8,0/(160·20) = 0,25 %, sem contar barras."""
    pos = [_faixa("y", (0.03, 3.0), 4.0, 5.0, 11, 10.0, 0.10), _faixa("y", (0.03, 3.0), 4.8, 6.0, 13, 10.0, 0.10)]
    pos[0].faixas[0].chave, pos[1].faixas[0].chave = "a", "b"
    t = dm.taxa_na_direcao(pos, "y", CAIXA, 0.20, LIMITES, lambda f: 20.0, 0.0015, (True,) * 4, {"a": (6.0, 4.0, 5.0), "b": (4.0, 4.8, 6.0)})
    assert t.area == pytest.approx(8.0) and t.rho == pytest.approx(0.0025)
    assert "necessários" in t.texto


@pytest.mark.parametrize("nome, rho", [("P3", 0.39), ("P5", 0.36), ("P7", 0.61), ("P8", 0.35), ("P11", 0.36)])
def test_a_taxa_segue_a_do_tqs(piso1, nome, rho):
    """FAC0003.DWG do TQS (%), a 6 %: com as barras adotadas saía de 10 a 25 % acima."""
    laje = piso1[3][nome].entrada.laje
    assert (laje.rho_x * laje.rho_y) ** 0.5 == pytest.approx(rho, rel=0.06)
