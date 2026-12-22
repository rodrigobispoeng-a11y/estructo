"""VI.11c2x (21/12/2026): P3 do lance 5 do modelo de geometria especial, +5,5 % de aço necessário acima do TQS.

Duas escolhas do TQS Pilar, cada uma com o seu critério (padrão «como o TQS»):

D-2432 (`pilares_le_viga_antes_da_laje`): no ℓ por direção da D-1841, com viga na direção a laje do nível não entra.
O TQS grava UMA viga de travamento por direção (PILAR\\INICIA.LST, HVx/HVy e DFSx/DFSy) e ℓe = FLAMB·PD; a espessura da
laje só aparece onde não há viga (HVy = 16 do P9 da OBRA-3). P3 da geometria: vigas de 50 cm em cima e embaixo e laje de
12 cm encostada; TQS PD = 3,00 m, FLAMB 1,000 (λ = 3,00·√12/0,20 = 51,96, LISPIL 52,0); o Estructo pegava o eixo da
laje em cima e o da viga embaixo: 3,00 + 0,25 − 0,06 = 3,19 m (λ 55,25).

D-2433 (`pilares_n_da_base_no_lance`): cada combinação leva ao lance inteiro um só Nd, o da base. No PARTEPL.LST do
P3 lance 5 a coluna «FICt» é a mesma no TOPO, no MEIO e na BASE e vale o FZ da base × 1,4 (combinação 14:
9,12 tf × 1,4 = 12,77 tf; «FdzT 12,8» com «MdyT 461,4 tf·cm» na seção do topo). Com o N do topo (11,93 tf) o As da
seção do topo sobe: 3,69 × 3,50 cm² do TQS (ASFOCS); com o N da base, 3,50.

Oráculo, à mão:
- Caso D-2432: fundação 0,00; Piso 1 a 3,00; Piso 2 a 6,00. Pilar 20 × 40 em (0, 0). Em cada piso, vigas de
  h = 0,50 em x e em y passando pelo pilar e laje de 12 cm encostada. Lance do Piso 2 (3,00 → 6,00):
  - com o critério: embaixo a viga (3,00 − 0,25 = 2,75), em cima a viga (6,00 − 0,25 = 5,75): ℓ = 3,00 m;
  - sem o critério (D-1841): embaixo o mais baixo (2,75), em cima o mais alto, a laje (6,00 − 0,06 = 5,94): ℓ = 3,19 m.
  Num nível sem viga na direção, a laje continua travando (eixo no meio da espessura), como na D-1841.
- Caso D-2433: combinação C1 com N = 100 kN no topo e 120 kN na base (o peso do lance entre eles): com o critério,
  todas as seções do lance (topo, base, intermediária e envoltória mínima) com N = 120; sem ele, o topo com 100.
"""
from __future__ import annotations

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import travamento_pilar as tp
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.obliqua import METODO_KAPPA_ITERATIVO
from estructo.pilares.secoes_lance import TOPO, analisar_lance_pilar_padrao


def _edificio(laje_em_cima=True, viga_y_em_cima=True):
    fund = Pavimento("Fundação", 0.0, 0.0)
    p1 = Pavimento("Piso 1", 3.00, 3.00)
    p2 = Pavimento("Piso 2", 6.00, 3.00)
    e = Edificio(pavimentos=[fund, p1, p2])
    for pv in (p1, p2):
        pv.vigas.append(el.Viga("VX" + pv.nome[-1], b=0.20, h=0.50, pontos=[(-4.0, 0.0), (4.0, 0.0)]))
        if pv is p1 or viga_y_em_cima:
            pv.vigas.append(el.Viga("VY" + pv.nome[-1], b=0.20, h=0.50, pontos=[(0.0, -4.0), (0.0, 4.0)]))
        if pv is p1 or laje_em_cima:
            pv.lajes.append(el.Laje("L" + pv.nome[-1], contorno=[(0.10, 0.20), (4.0, 0.20), (4.0, 4.0), (0.10, 4.0)],
                                    espessura=0.12))
    p = el.Pilar("P3", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=p2.id)
    el.sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.40
    e.pilares.append(p)
    return e, p, (fund, p1, p2)


def test_d2432_com_viga_na_direcao_a_laje_nao_entra():
    e, p, (_f, _p1, p2) = _edificio()
    assert tp.comprimentos_por_direcao(e, p, p2.id, 0.0, laje_so_sem_viga=True) == (
        pytest.approx(3.00, abs=1e-9), pytest.approx(3.00, abs=1e-9))
    # como antes (D-1841): o mais alto em cima é a laje
    assert tp.comprimentos_por_direcao(e, p, p2.id, 0.0) == (pytest.approx(3.19, abs=1e-9),
                                                              pytest.approx(3.19, abs=1e-9))


def test_d2432_sem_viga_na_direcao_a_laje_trava():
    # no Piso 2 só a viga em x: a direção y (deslocamento ao longo de y) fica com a laje, eixo 6,00 − 0,06
    e, p, (_f, _p1, p2) = _edificio(viga_y_em_cima=False)
    lx, ly = tp.comprimentos_por_direcao(e, p, p2.id, 0.0, laje_so_sem_viga=True)
    assert lx == pytest.approx(3.00, abs=1e-9)          # deslocamento em x: travado pela viga em x (eixo 5,75)
    assert ly == pytest.approx(5.94 - 2.75, abs=1e-9)   # 3,19: laje em cima, viga embaixo


def test_d2432_criterio_padrao_e_opcoes():
    from estructo import criterios as cr
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    assert cr.POR_CHAVE["pilares_le_viga_antes_da_laje"].padrao is True
    assert opcoes_dos_criterios().le_viga_antes_da_laje is True
    assert OpcoesPilar().le_viga_antes_da_laje is True


def _secoes(n_da_base):
    sec = SecaoConcreto.retangular(Concreto(30), 0.20, 0.40,
                                   [Barra(x, y, 12.5) for x in (-0.06, 0.06) for y in (-0.16, 0.16)])
    lance = LancePilar("L5", 3.0, 0.0, 3.0, 3.0, sec)
    es = [EsforcoPilar("P3", "L5", "topo", 3.0, "C1", N=100.0, Mx=45.0, My=2.0),
          EsforcoPilar("P3", "L5", "base", 0.0, "C1", N=120.0, Mx=-38.0, My=-2.0)]
    kw = {"n_da_base": True} if n_da_base else {}
    return analisar_lance_pilar_padrao(lance, es, 0.0, metodo=METODO_KAPPA_ITERATIVO, verificar=False,
                                       minimo_so_envoltoria=True, intermediaria_alfa_b=True, **kw)[0]


def test_d2433_um_n_por_combinacao_o_da_base():
    secoes = _secoes(True)
    assert {round(s.n, 6) for s in secoes} == {120.0}
    topo = next(s for s in secoes if s.estacao == TOPO)
    assert (topo.n, abs(topo.mx)) == (pytest.approx(120.0), pytest.approx(45.0))


def test_d2433_sem_o_criterio_o_topo_fica_com_o_n_do_topo():
    secoes = _secoes(False)
    topo = next(s for s in secoes if s.estacao == TOPO)
    assert topo.n == pytest.approx(100.0)
    assert {round(s.n, 6) for s in secoes} == {100.0, 120.0}


def test_d2433_criterio_padrao_e_opcoes():
    from estructo import criterios as cr
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    assert cr.POR_CHAVE["pilares_n_da_base_no_lance"].padrao is True
    o = opcoes_dos_criterios()
    assert o.n_da_base is True and o.kw_lance()["n_da_base"] is True
    assert "n_da_base" not in OpcoesPilar().kw_lance()       # padrão da classe: os argumentos ficam como antes
