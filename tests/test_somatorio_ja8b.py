"""JA.8b (19/12/2026): Ler cargas mais rápido e a janela aparecendo antes da conta.

- `_bases_dos_vazios` (as bases de todos os vazios em vetores) dá, bit a bit, o mesmo que `_base_do_vazio` vazio a
  vazio (oráculo: a conta de sempre), também com a fôrma girada e vazios cortados;
- com `memo`, os sólidos de vigas e lajes, os vazios com o centro dentro e as bases saem uma vez por planta e as plantas
  de dono de cada lance de pilar uma vez por leitura; o resultado é o mesmo de `somar` sem memo (oráculo), num tipo
  repetido com laje nervurada;
- a janela com `aos_poucos` mostra «…» até cada planta ser somada e termina com os mesmos números da janela que soma
  tudo antes de aparecer (oráculo)."""
import random

import pytest

from estructo.cargas import somatorios as som
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.elementos import VazioLaje
from estructo.modelo.formas_nervura import FormaNervura

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")

FORMA = FormaNervura("ATEX 61/21", "Atex", "bidirecional", 0.21, 0.61, 0.52, 0.45, 0.61, 0.52, 0.45)


@pytest.mark.parametrize("angulo", [0.0, 17.5, 90.0, -33.0])
def test_bases_em_vetores_iguais_bit_a_bit(angulo):
    rng = random.Random(int(angulo * 10) + 5)
    vazios = [VazioLaje((rng.uniform(-20, 40), rng.uniform(-20, 40)),
                        rng.choice((0.0, 0.0, 0.3, 0.45)), rng.choice((0.0, 0.0, 0.25, 0.5))) for _ in range(300)]
    n = el.NervuraLaje(FORMA, 0.05, angulo, 0.0, vazios)
    assert som._bases_dos_vazios(n, vazios) == [som._base_do_vazio(n, c) for c in vazios]
    assert som._bases_dos_vazios(n, []) == []


def _edificio():
    ed = Edificio("Memo", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=4),
                                                     Pavimento("Cobertura", 15.0, 3.0, "Cobertura")])
    fund, tipo, cob = ed.pavimentos
    vazios = [VazioLaje((0.61 * i + 0.45, 0.61 * j + 0.45), 0.0, 0.0) for i in range(9) for j in range(6)]
    for pav in (tipo, cob):
        for nome, pts in {"V1": [(0.0, 0.0), (6.0, 0.0)], "V2": [(0.0, 4.0), (6.0, 4.0)],
                          "V3": [(0.0, 0.0), (0.0, 4.0)], "V4": [(6.0, 0.0), (6.0, 4.0)],
                          "V5": [(3.0, 0.0), (3.0, 4.0)]}.items():
            pav.vigas.append(el.Viga(nome, id=f"{pav.nome}-{nome}", b=0.20, h=0.50, pontos=pts))
        laje = el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)], espessura=0.26)
        laje.tipo = "Nervurada"
        laje.nervura = el.NervuraLaje(FORMA, 0.05, 0.0, 0.0, list(vazios))
        pav.lajes.append(laje)
    for k, (x, y) in enumerate(((0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0), (3.0, 2.0))):
        p = el.Pilar(f"P{k + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        el.converter_pilar_antigo(ed, p)       # D-590: montado na convenção antiga, como em test_cargas_k4a
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.25, 0.25
        ed.pilares.append(p)
    return Projeto(edificios=[ed]), ed


def test_somar_com_memo_igual_ao_sem_no_tipo_nervurado():
    proj, ed = _edificio()
    memo = {}
    vistos = 0
    for inst in ed.instancias():
        com = som.somar(proj, ed, inst.pavimento_id, inst.indice, memo=memo)
        sem = som.somar(proj, ed, inst.pavimento_id, inst.indice)
        assert repr(com) == repr(sem)
        vistos += bool(com.vazios)
    assert vistos >= 5                                   # os vazios descontados de fato (tipo × 4 e cobertura)
    assert "donos" in memo and any(k[0] == "solidos" for k in memo if isinstance(k, tuple))
    assert sum(1 for k in memo if isinstance(k, tuple) and k[0] == "vazios") == 2      # uma por laje, não por ocorrência


def test_janela_aos_poucos_termina_igual(qtbot):
    from PySide6.QtWidgets import QApplication
    from estructo_ui.janelas.somatorio_cargas import JanelaSomatorioCargas
    proj, ed = _edificio()
    toda = JanelaSomatorioCargas(proj, ed, "SI")
    aos_poucos = JanelaSomatorioCargas(proj, ed, "SI", aos_poucos=True)
    qtbot.addWidget(toda); qtbot.addWidget(aos_poucos)
    ultima = aos_poucos.resumo.rowCount() - 1
    assert aos_poucos.resumo.item(ultima, 1).text() == "…" and not aos_poucos.somatorios
    assert aos_poucos.totais_do_edificio() is None
    qtbot.waitUntil(lambda: not aos_poucos._faltam, timeout=10000)
    QApplication.processEvents()
    assert {k: repr(v) for k, v in aos_poucos.somatorios.items()} == {k: repr(v) for k, v in toda.somatorios.items()}
    textos = lambda j: [[j.resumo.item(r, c).text() for c in range(5)] for r in range(j.resumo.rowCount())]
    assert textos(aos_poucos) == textos(toda)
    assert aos_poucos.planta.currentIndex() == toda.planta.currentIndex()
    assert aos_poucos.parcelas.rowCount() == toda.parcelas.rowCount() > 0
