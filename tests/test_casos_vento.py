"""VEN-02 (pedido de 09/11/2026): tabela de casos de vento e coeficiente de arrasto na aba Vento.

Dado de entrada, sem cálculo: o Ca é digitado pelo usuário e o "Calcular Ca" fica em construção até o G05
(decisão do Eng. Rodrigo no cartão de 09/11/2026: "Tabela agora, cálculo no G05").

Oráculos:
- Tabela padrão do TQS (captura enviada pelo Eng. Rodrigo): quatro casos, 90°, 270°, 0° e 180°, e
  excentricidade em todos os casos de 15 %.
- Conversão: 90° = π/2 rad, 270° = 3π/2 rad (ângulo interno em rad, ADR-0001).
"""
import math

import pytest
from PySide6.QtCore import Qt

from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo.arquivo_provisorio import ArquivoInvalido, de_dicionario, para_dicionario
from estructo.modelo import template_edificio as tpl
from estructo.modelo.vento import CasoVento, Vento, validar_vento
from estructo_ui.janelas.edificio import JanelaEdificio, proximo_angulo_vento


def test_casos_padrao_como_o_tqs():
    v = Vento()
    assert [round(math.degrees(c.angulo), 9) for c in v.casos] == [90.0, 270.0, 0.0, 180.0]
    assert math.isclose(v.casos[0].angulo, math.pi / 2) and math.isclose(v.casos[1].angulo, 3 * math.pi / 2)
    assert all(c.ca is None and c.cota_inicial is None for c in v.casos)     # Ca não informado
    assert v.excentricidade == 15.0 and v.casos_nas_plantas is True
    assert validar_vento(v) == []
    assert Vento().casos is not Vento().casos                                  # lista própria por edifício


def test_validacao_dos_casos():
    def campos(**kw):
        return [c for c, _ in validar_vento(Vento(**kw))]
    assert campos(casos=[CasoVento(0.0, 1.3), CasoVento(math.pi, 0.9, 12.0)]) == []
    assert campos(casos=[]) == []
    assert campos(casos=[CasoVento(0.0), CasoVento(0.0)]) == ["casos[1].angulo"]          # repetido
    assert campos(casos=[CasoVento(2 * math.pi)]) == ["casos[0].angulo"]                   # 360° = 0°
    assert campos(casos=[CasoVento(-0.1)]) == ["casos[0].angulo"]
    assert campos(casos=[CasoVento(0.0, 0.3)]) == ["casos[0].ca"]                          # fora da faixa
    assert campos(casos=[CasoVento(0.0, float("nan"))]) == ["casos[0].ca"]
    assert campos(casos=[CasoVento(0.0, None, float("inf"))]) == ["casos[0].cota_inicial"]
    assert campos(excentricidade=40.0) == ["excentricidade"]
    assert campos(casos_nas_plantas="sim") == ["casos_nas_plantas"]
    assert campos(casos="x") == ["casos"]
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.vento = Vento(casos=[CasoVento(0.0), CasoVento(0.0)])
    problemas = validar(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    assert any(p.severidade == ERRO and p.caminho == "edificios[0].vento.casos[1].angulo" for p in problemas)


def test_casos_vao_e_voltam_no_arquivo_e_no_template(tmp_path):
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.vento = Vento(35.0, "mapa", casos=[CasoVento(0.0, 1.25), CasoVento(math.pi / 2, 1.4, 6.0)],
                    excentricidade=7.5, casos_nas_plantas=False)
    p = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    assert de_dicionario(para_dicionario(p)).edificios[0].vento == e.vento
    destino = tpl.salvar(tpl.do_projeto(p, e), tmp_path / "t.json")
    lido = tpl.ler(destino).edificio.vento
    assert (lido.casos, lido.excentricidade, lido.casos_nas_plantas) == (e.vento.casos, 7.5, False)


def test_arquivo_antigo_sem_casos_fica_com_o_padrao_e_campo_estranho_e_recusado():
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    d = para_dicionario(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    vento = d["projeto"]["edificios"][0]["vento"]
    for campo in ("casos", "excentricidade", "casos_nas_plantas"):
        del vento[campo]
    assert de_dicionario(d).edificios[0].vento == Vento()
    vento["casos"] = [{"angulo": 0.0, "coef": 1.2}]
    with pytest.raises(ArquivoInvalido):
        de_dicionario(d)


def test_proximo_angulo_e_o_primeiro_multiplo_de_45_livre():
    assert math.isclose(proximo_angulo_vento([math.radians(a) for a in (90, 270, 0, 180)]), math.radians(45))
    assert proximo_angulo_vento([]) == 0.0
    assert proximo_angulo_vento([math.radians(a) for a in range(0, 360, 45)]) == 0.0


def _janela(qtbot):
    p = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(p, Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.0, 1.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo")]))
    j = JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    return j, e


def test_tabela_na_aba_vento(qtbot):
    j, e = _janela(qtbot)
    m = j.tabela_vento.modelo
    assert [m.headerData(k, Qt.Orientation.Horizontal) for k in range(3)] == \
        ["Ângulo (°)", "Ca", "Cota inicial (m)"]
    assert [m.data(m.index(r, 0)) for r in range(4)] == ["90,0", "270,0", "0,0", "180,0"]
    assert m.data(m.index(0, 1)) == ""                                       # Ca não informado
    assert not j.barra.botao_aplicar.isEnabled()
    m.setData(m.index(0, 1), "1,35")
    assert j.barra.botao_aplicar.isEnabled()
    assert j.vento().casos[0] == CasoVento(math.pi / 2, 1.35, None)
    m.setData(m.index(1, 1), "0,2")                                          # abaixo da faixa
    assert not j.barra.botao_aplicar.isEnabled()
    m.setData(m.index(1, 1), "")
    j.inserir_caso_vento()
    assert m.rowCount() == 5 and math.isclose(j.vento().casos[4].angulo, math.radians(45))
    m.setData(m.index(4, 0), "90")                                           # repetido: pendência
    assert not j.barra.botao_aplicar.isEnabled() and "repetido" in j.pendencias.text()
    j.tabela_vento.selectRow(4)
    j.tabela_vento.setCurrentIndex(m.index(4, 0))
    j._remover_selecionada(j.tabela_vento)
    assert m.rowCount() == 4 and j.barra.botao_aplicar.isEnabled()
    j.excentricidade_vento.setValue(7.5)
    j.casos_nas_plantas.setChecked(False)
    j.calcular_ca()
    assert "90°:" in j.nota_ca.text()        # D-472: sem elementos, cada caso diz o motivo e o Ca digitado fica
    novo = j.edificio()
    assert (novo.vento.casos[0].ca, novo.vento.excentricidade, novo.vento.casos_nas_plantas) == (1.35, 7.5, False)


def test_inserir_sem_angulo_livre_avisa(qtbot):
    j, _ = _janela(qtbot)
    for _ in range(4):
        j.inserir_caso_vento()
    assert j.tabela_vento.modelo.rowCount() == 8
    j.inserir_caso_vento()
    assert j.tabela_vento.modelo.rowCount() == 8 and "45°" in j.nota_ca.text()
