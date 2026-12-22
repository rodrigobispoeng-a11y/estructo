"""JA.8 (15/12/2026): Ler cargas guarda os sólidos dos pilares entre as plantas (`somar(..., memo=)`) e testa as caixas
das bases dos vazios de uma vez (`_perto_de_todas`). Oráculos: `somar` sem memo e `_perto` de cada base."""
import random

import pytest

from estructo.cargas import somatorios as som
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _edificio():
    ed = Edificio("Memo", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=3),
                                                     Pavimento("Cobertura", 12.0, 3.0, "Cobertura")])
    fund, tipo, cob = ed.pavimentos
    for pav in (tipo, cob):
        for nome, pts in {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
                          "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}.items():
            pav.vigas.append(el.Viga(nome, id=f"{pav.nome}-{nome}", b=0.20, h=0.50, pontos=pts))
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    for k, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5))):
        p = el.Pilar(f"P{k + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        el.converter_pilar_antigo(ed, p)       # D-590: montado na convenção antiga, como em test_cargas_k4a
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.25, 0.25
        ed.pilares.append(p)
    return Projeto(edificios=[ed]), ed


def test_somar_com_memo_igual_ao_sem():
    proj, ed = _edificio()
    memo = {}
    for inst in ed.instancias():
        com = som.somar(proj, ed, inst.pavimento_id, inst.indice, memo=memo)
        sem = som.somar(proj, ed, inst.pavimento_id, inst.indice)
        assert repr(com) == repr(sem)
    assert "pilares" in memo and memo["pilares"][1]               # os lances guardados de fato


def test_perto_de_todas_igual_a_perto_de_cada():
    rng = random.Random(3)
    obstaculos = [[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                  for x, y, w, h in ((rng.uniform(0, 10), rng.uniform(0, 10), rng.uniform(0.1, 2), rng.uniform(0.1, 2))
                                     for _ in range(60))]
    caixas = som._caixas(obstaculos)
    bases = []
    for _ in range(200):
        x, y = rng.uniform(0, 10), rng.uniform(0, 10)
        bases.append([(x, y), (x + 0.5, y), (x + 0.5, y + 0.5), (x, y + 0.5)])
    assert som._perto_de_todas(bases, caixas) == [som._perto(b, caixas) for b in bases]
    assert som._perto_de_todas([], caixas) == []
