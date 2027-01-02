"""MET.20a: tipo de estrutura «Metálica» nos Dados do edifício e a ribbon só com as ferramentas que servem a ele.

Oráculo: pedido do Eng. Rodrigo (25/12/2026) e a seção 3.2 de docs/analise/PERFIS-METALICOS-ESCOPO.md.
"""
import pytest

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import pre_moldado as pm
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.revisoes import calcular_hash
from estructo.processamento import assinatura_edificio
from estructo_ui.comandos import RegistroComandos
from estructo_ui.ferramentas_metalicas import FORA_IDS, FORA_PREFIXOS, SO_NO_METALICO, SO_NO_PRE_MOLDADO, fora
from estructo_ui.janela_principal import JanelaPrincipal


def _edificio(nome="A", tipo=pm.METALICA):
    return Edificio(nome=nome, uso="Residencial", tipo_estrutura=tipo,
                    pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Piso 1", 4.0, 3.0, "Tipo")])


def _projeto(*edificios):
    p = Projeto(obra=Obra("X", autores=["A"]))
    for e in edificios:
        adicionar_edificio(p, e)
    return p


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_tipo_no_modelo_no_arquivo_e_na_assinatura():
    e = _edificio()
    p = _projeto(e)
    assert pm.e_metalico(e) and not pm.e_pre_moldado(e) and pm.validar(e) == []
    assert "pre_moldados" not in p.funcionalidades
    assert de_dicionario(para_dicionario(p)).edificios[0].tipo_estrutura == pm.METALICA
    antes = assinatura_edificio(e), calcular_hash(p, e)
    e.pre_moldado.viga.fck = 60.0                          # os dados do pré-moldado não são lidos no metálico
    assert (assinatura_edificio(e), calcular_hash(p, e)) == antes
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    assert assinatura_edificio(e) != antes[0] and calcular_hash(p, e) != antes[1]


def test_lista_so_cita_comandos_que_existem(qapp, tmp_path):
    from PySide6.QtCore import QSettings
    ids = {c.id for c in RegistroComandos(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat)).todos()}
    assert FORA_IDS <= ids
    assert all(any(i.startswith(x) for i in ids) for x in FORA_PREFIXOS)
    ficam = ids - fora(ids)
    assert {"modelagem.viga", "modelagem.pilar", "modelagem.laje", "modelagem.fundacao", "cargas.vento",
            "cargas.plano_cobertura", "volumetria.trelica", "desenho.malha_eixos", "analise.processar",
            "dimensionamento.fundacoes.processar", "calculadora.mef", "calculadora.bloco"} <= ficam


def test_ribbon_busca_e_atalho_no_edificio_metalico(janela):
    from estructo_ui.busca import buscar
    janela.definir_projeto(_projeto(_edificio()))
    r = janela.ribbon
    janela.trocar_etapa(2)
    assert r.nomes_das_abas()[:6] == ["Modelo", "Estrutura metálica", "Ligações e fabricação", "Pilares", "Vigas", "Lajes"]
    assert not r.botoes["modelagem.viga"].isHidden() and r.botoes["vigas.consolo"].isHidden()
    assert r.botoes["lajes.escada"].isHidden() and not r.botoes["modelagem.laje"].isHidden()
    janela.trocar_etapa(5)
    assert r.nomes_das_abas() == ["Fundações", "Ver"]
    assert not janela.acoes_etapa[10].isVisible() and janela.acoes_etapa[9].isVisible()
    achado = next(a for a in buscar("escada", janela.registro, janela.projeto) if a.rotulo == "Escada")
    assert "fora do edifício metálico" in achado.detalhe
    janela.registro.executar("lajes.escada")
    assert "fora do edifício metálico" in janela.statusBar().currentMessage()


def test_dois_edificios_a_ribbon_segue_o_pavimento_de_trabalho(janela):
    concreto, aco = _edificio("Concreto", pm.MOLDADA_NO_LOCAL), _edificio("Aço")
    janela.definir_projeto(_projeto(concreto, aco))
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(concreto.pavimentos[1].id))
    janela.trocar_etapa(10)
    assert janela.registro.fora_do_tipo == SO_NO_METALICO | SO_NO_PRE_MOLDADO and not janela.ribbon.botoes["vigas.consolo"].isHidden()
    combo.setCurrentIndex(combo.findData(aco.pavimentos[1].id))
    assert janela.etapa_atual == 2                         # a etapa Protensão saiu de vista
    assert janela.ribbon.botoes["vigas.consolo"].isHidden()
    combo.setCurrentIndex(combo.findData(concreto.pavimentos[1].id))
    assert janela.acoes_etapa[10].isVisible() and not janela.ribbon.botoes["vigas.consolo"].isHidden()
    janela.trocar_etapa(5)
    assert "Protensão" not in janela.ribbon.nomes_das_abas()     # a funcionalidade do projeto continua mandando


def test_trocar_o_tipo_na_janela_e_desfazer(qtbot, janela):
    from estructo_ui.janelas.edificio import JanelaEdificio, SubstituirEdificio
    e = _edificio(tipo=pm.MOLDADA_NO_LOCAL)
    p = _projeto(e)
    janela.definir_projeto(p)
    j = JanelaEdificio(e, None, p)
    qtbot.addWidget(j)
    j.tipo_estrutura.setCurrentText(pm.METALICA)
    assert "Pré-moldados" not in [j.abas.tabText(k) for k in range(j.abas.count()) if j.abas.isTabVisible(k)]
    assert j.barra.botao_aplicar.isEnabled()
    janela._configurar(SubstituirEdificio(p, e, j.edificio()))
    assert pm.e_metalico(e) and janela.ribbon.botoes["vigas.consolo"].isHidden()
    janela.pilha_configuracoes.undo()
    assert not pm.e_metalico(e) and not janela.ribbon.botoes["vigas.consolo"].isHidden()
