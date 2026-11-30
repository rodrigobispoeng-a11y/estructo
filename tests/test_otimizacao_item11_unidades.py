"""Item 11 da revisão de otimização (27/11/2026): as telas de blocos e de pilares escrevem a força na unidade do
projeto (tf no perfil TQS, kN no SI), não mais «kN» fixo, e usam o formatador único `unidades.formatar_numero`.

Oráculo à mão: 1 tf = 1000 kg × 9,80665 m/s² = 9,80665 kN (gravidade padrão, a definição do kgf); 330 kN =
330 / 9,80665 = 33,650 tf → «33,7» com uma casa; 98,0665 kN = 10,000 tf; 1 tf·m = 9,80665 kN·m.
"""
from __future__ import annotations

import pytest

from estructo import unidades as un


def test_formatar_grandeza_na_unidade_da_tela():
    un.definir_apresentacao()                                         # perfil TQS: tf
    assert un.em_apresentacao(98.0665, "forca") == pytest.approx(10.0)
    assert un.formatar_grandeza(330.0, "forca") == "33,7"
    assert un.formatar_grandeza(98.0665, "forca", com_unidade=True) == "10,0 tf"
    assert un.formatar_grandeza(19.6133, "momento", 2, com_unidade=True) == "2,00 tf·m"
    assert un.formatar_grandeza(12345.0, "forca", 0) == "1.259"       # 12 345 / 9,80665 = 1 258,8: ponto de milhar
    un.definir_apresentacao(un.PERFIS["SI"])
    assert un.formatar_grandeza(330.0, "forca", com_unidade=True) == "330,0 kN"


def _bloco():
    from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
    est = tuple(Estaca(f"E{k + 1}", x, y, 0.4) for k, (x, y) in enumerate(((-0.75, -0.75), (0.75, -0.75),
                                                                           (0.75, 0.75), (-0.75, 0.75))))
    return Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.0, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)


def _visualizador_com_reacoes(qtbot):
    """N = 1200 kN e My = 90 kN·m (CAR2, R1 Nokkentved): 300 ± 30 → 270 e 330 kN (o mesmo caso de
    test_blocos_vista.test_tela_mostra_o_dominio, conta à mão)."""
    from estructo.fundacoes.blocos import cargas as cg
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo_ui.blocos.visualizador import VisualizadorBloco
    casos = [cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1200)}),
             cg.CasoCarga("V", cg.VENTO, {"P1": Esforcos(My=90)})]
    combs, _ = cg.gerar(casos, finalidades=(cg.ELU, cg.CARACTERISTICA), com_peso_proprio=False)
    v = VisualizadorBloco(_bloco(), combs)
    qtbot.addWidget(v)
    v.metodo.setCurrentIndex(1)
    v.combinacao.setCurrentIndex(next(i for i, c in enumerate(combs) if c.nome == "CAR2"))
    return v


def test_visualizador_do_bloco_em_tf_no_perfil_tqs(qtbot):
    un.definir_apresentacao()
    v = _visualizador_com_reacoes(qtbot)
    col = {v.tab_reacoes.item(i, 0).text(): v.tab_reacoes.item(i, 1).text() for i in range(4)}
    assert col == {"E1": "27,5", "E2": "33,7", "E3": "33,7", "E4": "27,5"}      # 270/9,80665 = 27,53; 330 → 33,65
    assert v.tab_reacoes.horizontalHeaderItem(1).text() == "R comb. (tf)"
    assert v.tab_barras.horizontalHeaderItem(2).text() == "Força (tf)"
    assert v.planta.reacoes["E2"] == pytest.approx(330)                          # o dado continua em kN


def test_visualizador_do_bloco_em_kn_no_perfil_si(qtbot):
    un.definir_apresentacao(un.PERFIS["SI"])
    v = _visualizador_com_reacoes(qtbot)
    assert v.tab_reacoes.item(1, 1).text() == "330,0"
    assert v.tab_reacoes.horizontalHeaderItem(1).text() == "R comb. (kN)"


def test_campo_de_tensoes_rotulos_na_unidade_do_projeto():
    from estructo_ui.blocos import campo_tensoes as ct
    un.definir_apresentacao()
    assert ct._f(98.0665) == "10,0 tf" and ct._m(98.0665) == "10,0 tf·m"
    un.definir_apresentacao(un.PERFIS["SI"])
    assert ct._f(98.0665) == "98,1 kN" and ct._m(98.0665) == "98,1 kN·m"


def test_visualizador_do_pilar_abre_na_unidade_do_projeto(qtbot):
    from estructo_ui.pilares.visualizador import exemplo
    un.definir_apresentacao(un.PERFIS["SI"])
    v = exemplo()
    qtbot.addWidget(v)
    assert v.unidade.currentData() == "kN"
    un.definir_apresentacao()
    v2 = exemplo()
    qtbot.addWidget(v2)
    assert v2.unidade.currentData() == "tf"
