"""D-1552 (10/12/2026): o pilar que nasce na fundação tem a base do pórtico na cota do nascimento, sem descer a altura da
fundação (HFUN), como o .POR do TQS V26.

Oráculo: .POR do TQS V26 de duas obras (pasta privada): OBRA-9 (reconstrução em Modelo IV), P12 «NAS AP8012» com HFUN 40
no Subsolo (cota −1,05): o nó da base fica engastado em −1,05; OBRA-4: os apoios ficam no topo do bloco. Com o critério
`portico_base_na_altura_fundacao` = 1 volta a regra antiga (D-51), a base desce a HFUN.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _caso():
    ed = Edificio("B", "Residencial", pavimentos=[Pavimento("Subsolo", -1.05, 3.0, "Fundação"),
                                                  Pavimento("Térreo", 1.95, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 4.95, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    sub, _ter, cob = ed.pavimentos
    p = el.Pilar("P12", x=0.0, y=0.0, nasce_pavimento_id=sub.id, morre_pavimento_id=cob.id, altura_fundacao=0.40)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.14, 0.40
    ed.pilares.append(p)
    return proj, ed


def _base(s):
    return min(n.z for n in s.nos)


def test_base_na_cota_do_nascimento_como_o_tqs():
    proj, ed = _caso()
    assert _base(portico.gerar(proj, ed)) == pytest.approx(-1.05)


def test_criterio_desce_a_altura_da_fundacao():
    proj, ed = _caso()
    proj.criterios.append(Criterio("portico_base_na_altura_fundacao", 1.0, "edifício", ed.id))
    assert _base(portico.gerar(proj, ed)) == pytest.approx(-1.45)
