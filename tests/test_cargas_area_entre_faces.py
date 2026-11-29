"""D-375: área das cargas distribuídas da laje entre as faces das vigas e dos pilares, como o TQS (AREA do LDF).

Oráculo à mão (geometria plana). Laje L1 de 4,00 × 5,00 m com o contorno nos eixos das vigas; vigas 20 × 50 nos quatro
lados, centradas nos eixos; pilares 40 × 40 centrados nos quatro cantos; carga variável de 2,0 kN/m² na laje.
- Contorno: 4,00 × 5,00 = 20,00 m² → 40,00 kN (regra antiga, critério «Contorno da laje»).
- Entre as faces das vigas: [0,1; 3,9] × [0,1; 4,9] = 3,80 × 4,80 = 18,24 m².
- Cada pilar ocupa [−0,2; 0,2]² em torno do canto; dentro das faces das vigas fica o quadrado de 0,10 × 0,10 =
  0,01 m² em cada canto: 18,24 − 4 × 0,01 = 18,20 m² → 36,40 kN.
- Com um furo de 1,00 × 1,00 m no meio: 18,20 − 1,00 = 17,20 m² → 34,40 kN.
- Viga de outro nível (V9 com DFS de 2 m, abaixo da laje) atravessando a laje em x = 2,0 não tira área (no LDF real a viga
  de outro nível não entra no AREA, D-375).
"""
import pytest

from estructo.cargas import somatorios as som
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _caso(pilares=True):
    ed = Edificio("Área", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    tipo = ed.pavimentos[1]
    eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 5.0), (4.0, 5.0)],
             "V3": [(0.0, 0.0), (0.0, 5.0)], "V4": [(4.0, 0.0), (4.0, 5.0)]}
    for nome, pts in eixos.items():
        tipo.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.50, pontos=pts))
    laje = el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 5.0), (0.0, 5.0)], espessura=0.12)
    laje.cargas = [el.CargaAplicada("Variável", 2.0, "uso")]
    tipo.lajes.append(laje)
    if pilares:
        for k, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 5.0), (0.0, 5.0)), start=1):
            pl = el.Pilar(f"P{k}", x=x, y=y, nasce_pavimento_id=ed.pavimentos[0].id,
                          morre_pavimento_id=tipo.id)
            el.converter_pilar_antigo(ed, pl)   # D-590: montado na convenção antiga, como nos testes da grelha
            el.sincronizar_lances(ed, pl)
            for lc in pl.lances:
                lc.b, lc.h = 0.40, 0.40
            ed.pilares.append(pl)
    return proj, ed, tipo, laje


def _variavel(proj, ed, tipo):
    return som.somar(proj, ed, tipo.id).total("Variável")


def test_area_entre_as_faces_das_vigas_e_dos_pilares_e_o_padrao():
    proj, ed, tipo, _laje = _caso()
    assert _variavel(proj, ed, tipo) == pytest.approx(2.0 * 18.20, rel=1e-9)


def test_area_so_das_vigas_sem_pilares():
    proj, ed, tipo, _laje = _caso(pilares=False)
    assert _variavel(proj, ed, tipo) == pytest.approx(2.0 * 18.24, rel=1e-9)


def test_criterio_contorno_volta_a_regra_dos_eixos():
    proj, ed, tipo, _laje = _caso()
    proj.criterios.append(Criterio("cargas_area_laje", som.AREA_CONTORNO, "edifício", ed.id))
    assert _variavel(proj, ed, tipo) == pytest.approx(40.0, rel=1e-12)


def test_furo_desconta_da_area_entre_faces():
    proj, ed, tipo, laje = _caso()
    laje.furos = [[(1.5, 2.0), (2.5, 2.0), (2.5, 3.0), (1.5, 3.0)]]
    assert _variavel(proj, ed, tipo) == pytest.approx(2.0 * 17.20, rel=1e-9)


def test_viga_de_outro_nivel_nao_tira_area():
    proj, ed, tipo, _laje = _caso()
    tipo.vigas.append(el.Viga("V9", id="V9", b=0.20, h=0.50, pontos=[(2.0, 0.0), (2.0, 5.0)], dfs=2.0))
    assert _variavel(proj, ed, tipo) == pytest.approx(2.0 * 18.20, rel=1e-9)
