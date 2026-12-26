"""D-4172 (VI.11l6): γn da laje maciça em balanço com menos de 19 cm (NBR 6118:2023, 13.2.4.1, Tabela 13.2).

Oráculos: a tabela da norma (1,45 em 10 cm; 1,20 em 15; 1,00 em 19) e o IBRACON v. 1, B07, ex. 10 (γn = 1,35 em 12 cm); a sacada de 1 m com
carga uniforme, com o momento q·ℓ²/2 na face da viga; e o Md,mín = 0,8·W0·fctk,sup à mão."""
import dataclasses

import pytest

from estructo.lajes import balanco as bl
from estructo.lajes import dimensionamento as dm
from estructo.lajes import memoria as mm
from estructo.lajes import processamento as lp
from estructo.modelo import Criterio, Laje, Pavimento, Viga
from test_fatia_laje_continuidade import caso_duas


@pytest.mark.parametrize("h, esperado", [(0.10, 1.45), (0.12, 1.35), (0.15, 1.20), (0.18, 1.05), (0.19, 1.0), (0.25, 1.0)])
def test_tabela_da_norma(h, esperado):
    assert bl.gama_n(h) == pytest.approx(esperado)


def _planta(*lajes, vigas=None):
    vigas = vigas or [[(0, 0), (4, 0)], [(0, 4), (4, 4)], [(0, 0), (0, 4)], [(4, 0), (4, 4)]]
    return Pavimento(nome="Tipo", vigas=[Viga(nome=f"V{i}", b=0.2, h=0.5, pontos=p) for i, p in enumerate(vigas, 1)], lajes=list(lajes))


def _laje(x0, y0, x1, y1, nome="L1", h=0.10, **k):
    return Laje(nome=nome, espessura=h, contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], **k)


def test_fracao_do_contorno_livre():
    dentro, sacada = _laje(0, 0, 4, 4), _laje(0, 4, 4, 5, "L2")
    pav = _planta(dentro, sacada)
    assert bl.fracao_livre(dentro, pav) == pytest.approx(0.0, abs=0.02)
    assert bl.fracao_livre(sacada, pav) == pytest.approx(6 / 10, abs=0.03)          # três lados livres: 1 + 4 + 1 de 10 m


def test_a_junta_com_outra_laje_sem_viga_conta_como_livre():
    a, b = _laje(0, 4, 4, 5, "L2"), _laje(0, 5, 4, 6, "L3")
    assert bl.fracao_livre(a, _planta(a, b)) == pytest.approx(6 / 10, abs=0.03)


def test_pilar_no_bordo_e_apoio():
    sacada = _laje(0, 4, 4, 5)
    pilar = [(0.0, 4.9), (2.0, 4.9), (2.0, 5.1), (0.0, 5.1)]                        # 2 m do bordo da ponta e 0,1 m do lado
    assert bl.fracao_livre(sacada, _planta(sacada), [pilar]) == pytest.approx((6 - 2.1) / 10, abs=0.03)


def test_patamar_de_escada_e_rampa_nao_sao_balanco():
    patamar, rampa = _laje(0, 4, 4, 5, patamar=True), _laje(0, 4, 4, 5, "R1", rampa=[0.0, 0.0, 1.5, 1.5])
    assert bl.fracao_livre(patamar, _planta(patamar)) == 0.0
    assert bl.fracao_livre(rampa, _planta(rampa)) == 0.0


COMPRIMENTO, SACADA, CARGA = 12.0, 1.0, 3.0


def _sacada(h=0.10, patamar=False, fracao=None):
    """L1 de 3 × 12 m sobre vigas nos quatro lados e a sacada L2 de 1 × 12 m, sem viga na ponta nem nos lados. Peso próprio mais 3,0 kN/m²."""
    proj, ed, ter = caso_duas(l=3.0, ly=COMPRIMENTO, h=h, carga=CARGA)
    _l1, l2 = ter.lajes
    l2.contorno = [(3.0, 0.0), (3.0 + SACADA, 0.0), (3.0 + SACADA, COMPRIMENTO), (3.0, COMPRIMENTO)]
    l2.patamar = patamar
    ter.vigas = [v for v in ter.vigas if v.nome != "V5"]
    for v in ter.vigas[:2]:
        v.pontos = v.pontos[:2]
    ed.pilares = [p for p in ed.pilares if p.x < 5.0]
    if fracao is not None:
        proj.criterios.append(Criterio("lajes_balanco_fracao_livre", fracao, "edifício", ed.id))
    lajes = lp.processar_pavimento(proj, ed, ter.id).lajes
    return [lajes[q.id] for q in ter.lajes]


@pytest.fixture(scope="module")
def com_e_sem(lajes_padrao_tqs_d2463):
    """A sacada de 10 cm como ela é e a mesma com o critério em 100 %, que a tira da regra."""
    return _sacada(), _sacada(fracao=1.0)


def test_o_momento_da_sacada_sai_com_gama_n(com_e_sem):
    """À mão, no meio do comprimento, longe dos cantos: Md = γf·q·ℓ²/2 no eixo da viga, ℓ = 1,0 m; q = 25·0,10 + 3,0 = 5,5 kN/m²;
    1,4·5,5·1,0²/2 = 3,85 kN·m/m; × 1,45 = 5,5825. A grelha com a mesma sacada fora da regra dá os 3,85."""
    (l1, l2), (_, sem) = com_e_sem
    meio = lambda q: min(q.momentos.faixas["x0"], key=lambda f: abs(f.coord - COMPRIMENTO / 2)).m                    # noqa: E731
    assert l1.gama_n == 1.0 and l2.gama_n == pytest.approx(1.45) and sem.gama_n == 1.0
    assert meio(sem) == pytest.approx(3.85, rel=0.01)
    assert meio(l2) == pytest.approx(5.5825, rel=0.01)
    assert l2.momentos.negativo["x0"] == pytest.approx(1.45 * sem.momentos.negativo["x0"], rel=1e-9)


def test_o_momento_minimo_sai_com_gama_n():
    """Md,mín = 0,8·(b·h²/6)·fctk,sup: fctk,sup = 1,3·0,3·30^(2/3) = 3,7653 MPa; 0,8·0,1²/6·3765,3 = 5,0204 kN·m/m; × 1,45 = 7,2796."""
    par = dm.ParametrosLaje(cobrimento=0.025, fck=30.0)
    assert dm.md_minimo(0.10, par) == pytest.approx(5.0204, rel=1e-3)
    assert dm.md_minimo(0.10, dataclasses.replace(par, gama_n=1.45)) == pytest.approx(7.2796, rel=1e-3)


def test_a_barra_do_apoio_da_sacada_leva_a_minima_com_gama_n(com_e_sem):
    """O momento da sacada (cerca de 6,9 no canto) fica abaixo da mínima majorada (7,28 com C30): a barra que passa para a L1 leva a mínima × γn."""
    (l1, l2), (a, _b) = com_e_sem
    cam = lambda q: q.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1")                                        # noqa: E731
    assert cam(l1).as_min > 1.40 * cam(a).as_min                                 # a mínima cresce com o momento, um pouco mais que 1,45
    assert cam(l1).as_efetiva >= cam(l1).as_min - 1e-9


def test_o_aviso_diz_a_fracao_a_altura_e_o_coeficiente(com_e_sem):
    (l1, l2), _ = com_e_sem
    (aviso,) = [a for a in l2.avisos if "balanço" in a]
    assert "h = 10 cm" in aviso and "1,45" in aviso and "13.2.4.1" in aviso
    assert not [a for a in l1.avisos if "balanço" in a]


def test_a_memoria_diz_o_gama_n_so_na_sacada(com_e_sem):
    (l1, l2), _ = com_e_sem
    dados = lambda q: " ".join(mm.memoria_laje(q)[0].linhas)                                                         # noqa: E731
    assert "γn = 1,45" in dados(l2) and "γn" not in dados(l1)


def test_abaixo_de_10_cm_avisa_que_a_norma_nao_admite():
    _l1, l2 = _sacada(h=0.08)
    assert l2.gama_n == pytest.approx(1.55)
    assert any("abaixo dos 10 cm" in a for a in l2.avisos)


@pytest.mark.parametrize("caso", [dict(h=0.19), dict(patamar=True)])
def test_sem_gama_n_com_19_cm_e_no_patamar(caso):
    _l1, l2 = _sacada(**caso)
    assert l2.gama_n == 1.0 and not any("em balanço (" in a for a in l2.avisos)
