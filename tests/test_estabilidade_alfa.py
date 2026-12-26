"""S.11c: parâmetro de instabilidade α (NBR 6118:2023, 15.5.2) e relatório de estabilidade por caso de vento.

Oráculos:
1. IBRACON, Estruturas de Concreto Armado, vol. 2 (2024), cap. B12, 12.7.5 (Exemplo 1, p. 202–203): forças de vento por
   piso da 12.7.3 (as mesmas de `test_vento_forcas`), H = 11,2 m, Nk = 3267,41 kN; deslocamentos do topo dos pórticos
   ΔP = 0,0057 m (0°) e 0,0088 m (90°); barra unitária ΔB = 9327,55 e 17509,75; (EI)eq = 1 636 412,28 e
   1 989 744,49 kN·m²; α = 0,510 e 0,453. O 0,510 impresso não sai da própria expressão do livro:
   11,2·√(3267,41/1 636 412,28) = 0,5005 (conferido à mão; a 90° a mesma conta dá 0,4539, que bate com o 0,453). O teste
   usa a expressão do livro com os dados do livro (0,5005) e registra a diferença (D-369); o TQS do livro deu 0,49.
2. Pilar isolado em balanço (à mão): 20 × 40 cm, C30, pisos a 3 e 6 m, sem vigas. Ecs majorado = 1,1·Ecs (15.5.1) com
   Eci = 5600·√30 = 30 672,46 MPa (8.2.8, αE = 1) e αi = 0,8 + 0,2·30/80 = 0,875 → 29 522,24 MPa (o mesmo valor do
   IBRACON, p. 203). Vento a 0° (X), lado de 20 cm em X: I = 0,40·0,20³/12. (EI)eq do pilar equivalente = E·I do
   próprio pilar; Nk = peso próprio = 0,20·0,40·6·25 = 12 kN; α = 6·√(12/(E·I)).
"""
import math

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import combinacoes as cm
from estructo.analitico import estabilidade as es
from estructo.analitico import vento as vt
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.vento import CasoVento

COTAS = (2.8, 5.6, 8.4, 11.2)
FX = (10.080, 11.905, 13.121, 7.030)          # IBRACON 12.7.3, direção x (0°), kN
FY = (18.920, 22.345, 24.629, 13.195)         # direção y (90°)


@pytest.mark.norma("NBR 6118", "15.5.2")
def test_ibracon_exemplo_1_alfa():
    db_x = es.deslocamento_unitario(COTAS, FX, 11.2)
    db_y = es.deslocamento_unitario(COTAS, FY, 11.2)
    assert db_x == pytest.approx(9327.55, rel=2e-4)
    assert db_y == pytest.approx(17509.75, rel=2e-4)
    assert 9327.55 / 0.0057 == pytest.approx(1636412.28, rel=1e-6)          # a conta do livro
    # 0°: o livro imprime 0,510, mas a expressão dele com os dados dele dá 0,5005 (ver o cabeçalho e a D-369)
    assert es.alfa(11.2, 3267.41, 9327.55 / 0.0057) == pytest.approx(0.5005, abs=5e-4)
    assert es.alfa(11.2, 3267.41, 17509.75 / 0.0088) == pytest.approx(0.453, abs=1e-3)      # 0,4539 truncado no livro
    assert es.alfa(11.2, 3267.41, db_y / 0.0088) == pytest.approx(0.453, abs=1e-3)


@pytest.mark.norma("NBR 6118", "15.5.2")
def test_alfa1():
    assert [es.alfa1(n) for n in (1, 2, 3)] == pytest.approx([0.3, 0.4, 0.5])
    assert es.alfa1(4) == 0.6 and es.alfa1(9, "só pórticos (0,5)") == 0.5
    assert es.alfa1(4, "só pilares-parede (0,7)") == 0.7
    with pytest.raises(ValueError):
        es.alfa1(0)
    with pytest.raises(ValueError):
        es.alfa1(5, "outro")


def test_deslocamento_unitario_bordas():
    # uma força no topo: F·H³/3
    assert es.deslocamento_unitario([5.0], [2.0], 5.0) == pytest.approx(2.0 * 125.0 / 3.0)
    assert es.deslocamento_unitario([0.0, -1.0], [3.0, 3.0], 5.0) == 0.0
    with pytest.raises(ValueError):
        es.deslocamento_unitario([6.0], [1.0], 5.0)


def _balanco():
    ed = Edificio("C", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=2)])
    proj = Projeto(edificios=[ed])
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.40
    ed.pilares.append(p)
    ed.vento.v0, ed.vento.categoria, ed.vento.classe, ed.vento.excentricidade = 40.0, "II", "A", 0.0
    ed.vento.casos = [CasoVento(0.0, ca=1.2)]
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", ed.id))
    return proj, ed


@pytest.mark.norma("NBR 6118", "15.5.2")
def test_pilar_em_balanco_alfa_a_mao():
    proj, ed = _balanco()
    proj.criterios.append(Criterio("alfa_rigidez_reduzida", 0.0, "edifício", ed.id))      # D-2602: a conta à mão é a da inércia bruta
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, _avisos = vt.acoes_horizontais(proj, ed, snap)
    r = cm.resolver_casos(s)
    linhas = es.relatorio(proj, ed, s, r)
    assert [ln.caso for ln in linhas] == ["Vento 0°"]
    ln = linhas[0]
    e = 1.1 * 0.875 * 5600.0 * math.sqrt(30.0) * 1000.0      # kN/m²
    ei = e * 0.40 * 0.20 ** 3 / 12.0
    assert ln.ctot == pytest.approx(12.0, rel=1e-9)
    forcas = [(s.no(c.no).z, c.forca[0]) for c in s.cargas_nodais if c.caso == "Vento 0°"]
    assert ln.chor == pytest.approx(sum(f for _z, f in forcas))
    assert ln.m1 == pytest.approx(sum(z * f for z, f in forcas), rel=1e-9)
    a = ln.alfa
    assert (a.htot, a.n, a.alfa1) == (pytest.approx(6.0), 2, pytest.approx(0.4))
    assert ei == pytest.approx(7872.60, rel=1e-5)                       # à mão: 29 522 245·0,40·0,008/12
    assert a.ei_eq == pytest.approx(ei, rel=1e-6)
    assert a.valor == pytest.approx(0.2343, abs=1e-4)                  # 6·√(12/7872,60)
    assert a.valor == pytest.approx(6.0 * math.sqrt(12.0 / ei), rel=1e-6)
    assert a.nos_fixos
    assert ln.gama_z is not None and 1.0 < ln.gama_z < 1.1


def test_relatorio_sem_vento_e_criterio_do_contraventamento():
    proj, ed = _balanco()
    proj.criterios.append(Criterio("alfa1_contraventamento", "só pórticos (0,5)", "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert es.relatorio(proj, ed, snap, cm.resolver_casos(snap)) == []      # sem casos de vento
    s, _ = vt.acoes_horizontais(proj, ed, snap)
    linhas = es.relatorio(proj, ed, s, cm.resolver_casos(s))
    assert linhas[0].alfa.alfa1 == pytest.approx(0.4)                    # n = 2 ≤ 3: o tipo não muda


@pytest.mark.norma("NBR 6118", "15.5.2")
def test_alfa_com_a_rigidez_do_gama_z_d2602():
    """D-2602: como o PORALF do TQS (EST-OP-CARGAS-16B: α 0,871 e 0,837, com o deslocamento de ELU), o α sai da rigidez do γz.
    À mão no mesmo balanço: EI·0,8 (15.7.3) e deslocamento × 10/9,80665 (D-2600) → (EI)eq = 7872,60·0,8/1,019716 = 6176,31;
    α = 6·√(12/6176,31) = 0,2645."""
    proj, ed = _balanco()
    s, _ = vt.acoes_horizontais(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    [ln] = es.relatorio(proj, ed, s, cm.resolver_casos(s))
    assert ln.alfa.ei_eq == pytest.approx(6176.31, rel=1e-5)
    assert ln.alfa.valor == pytest.approx(0.2645, abs=1e-4)
    assert "rigidez reduzida" in ln.alfa.rigidez
