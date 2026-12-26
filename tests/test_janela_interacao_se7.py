"""SE.7: a janela da interação solo-estrutura, os critérios que ela grava e o botão. Os números são os do `modelo_conjunto`, testado à parte."""
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from estructo import unidades as un
from estructo.analitico import molas_blocos as mbl
from estructo.criterios import valor_efetivo
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo import Criterio
from estructo.unidades import KN_POR_TF
from estructo_ui.janelas import interacao_solo_estrutura as ise
from tests.test_modelo_conjunto_se7 import COMBS, quatro, resolver
from tests.test_portico_molas_reacoes_se3e import PESO, criterio

FORCAS = {"PP": [(0.0, 1000.0)], "Variável": [(30.0, 200.0)]}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def janela(fatores=(), calcular=None):
    ed, projeto, _m = quatro(FORCAS, fatores)
    j = ise.JanelaInteracao(projeto, ed, configurar=lambda novos: setattr(projeto, "criterios", novos),
                            calcular=calcular or (lambda: mc.calcular(projeto, ed, resolver(FORCAS))))
    return ed, projeto, j


def linha(t, i):
    return [t.item(i, c).text() for c in range(t.columnCount())]


def valor(projeto, ed, chave):
    return valor_efetivo(chave, projeto.criterios, ed.norma, edificio=ed.id).valor


def test_processar_mostra_blocos_estacas_e_molas(app):
    _ed, projeto, j = janela()
    assert j.modelo is None and j.tabela_blocos.rowCount() == 0 and "Processar" in j.estado.text()
    antes = list(projeto.criterios)
    j.processar()
    assert projeto.criterios == antes                                # nada mudou na tela: nada gravado
    bloco = linha(j.tabela_blocos, 0)
    assert bloco[0] == "B1" and bloco[2] == "4 ø40 × 8,5 m"
    e = j.modelo.elementos[0]
    assert f"{un.formatar_numero((1200.0 + PESO) / 4 / KN_POR_TF, 1)} tf por estaca" in j.tabela_blocos.item(0, 0).toolTip()
    assert j.tabela_estacas.rowCount() == 4 and linha(j.tabela_estacas, 0)[1:3] == ["-50", "-50"]
    assert j.tabela_molas.rowCount() == len(j.modelo.fuste(e.id, 0).nos)
    no = j.modelo.fuste(e.id, 0).nos[3]
    assert linha(j.tabela_molas, 3)[3:] == [un.formatar_numero(k / KN_POR_TF, 0) for k in (no.kz, no.kh)]
    _menor, maior = j.figura.extremos(ise.DIAGRAMAS[0])
    assert maior == pytest.approx(max(float(j.modelo.esforcos(e.id, c.nome)[0].n.max()) for c in COMBS[:2]) / KN_POR_TF)
    j.combinacao.setCurrentIndex(j.combinacao.findData("ELU2"))
    _menor, maior = j.figura.extremos(ise.DIAGRAMAS[0])
    assert maior == pytest.approx(float(j.modelo.esforcos(e.id, "ELU2")[0].n.max()) / KN_POR_TF)
    assert {linha(j.tabela_extremos, i)[4] for i in range(j.tabela_extremos.rowCount())} == {"ELU2"}
    assert "alinhamento" not in j.avisos.text()                      # quatro estacas em duas direções
    j.grab()                                                         # a figura desenha
    j.plano.setCurrentIndex(1)
    j.grab()


def test_criterios_da_tela_vao_ao_edificio(app):
    ed, projeto, j = janela()
    projeto.criterios.append(Criterio("portico_molas_iteracoes", 3.0, "escritório"))
    j._ler_criterios()
    assert j.voltas.value() == 3
    j.fatores["portico_molas_vertical_minimo"].setValue(0.5)
    j.voltas.setValue(2)
    j.processar()
    assert valor(projeto, ed, "portico_molas_vertical_minimo") == 0.5 and valor(projeto, ed, "portico_molas_iteracoes") == 2
    assert j.modelo.modelos == (mbl.MINIMO, mbl.MAXIMO) and j.molas.count() == 3
    assert j.tabela_molas.columnCount() == 7 and j.tabela_extremos.columnCount() == 6
    j.fatores["portico_molas_vertical_minimo"].setValue(1.0)
    assert "Processar" in j.estado.text()                            # resultado de critério antigo não passa por atual
    j.voltas.setValue(3)
    j.processar()
    assert not [c for c in projeto.criterios if c.escopo == "edifício" and c.chave != ise.BASE_PORTICO]   # de volta ao do escritório


def test_agregar_so_quando_pedido(app):
    ed, projeto, j = janela()
    j.processar()
    assert valor(projeto, ed, ise.BASE_PORTICO) == 0.0 and not j.botao_agregar.isChecked()
    j.botao_agregar.click()
    assert valor(projeto, ed, ise.BASE_PORTICO) == mbl.DISCRETIZADA and "F5" in j.nota.text()
    j.botao_agregar.click()
    assert valor(projeto, ed, ise.BASE_PORTICO) == 0.0 and "fora do pórtico" in j.nota.text()


def test_erro_e_bloco_sem_sondagem(app):
    def falha():
        raise ValueError("sem dado")
    _ed, _p, j = janela(calcular=falha)
    j.processar()
    assert "sem dado" in j.estado.text() and j.tabela_blocos.rowCount() == 0
    ed, projeto, j = janela()
    ed.pavimentos[0].sondagens.clear()
    j.processar()
    assert linha(j.tabela_blocos, 0)[-1] == "Base dos critérios" and "sem sondagem" in j.avisos.text()
    assert j.tabela_estacas.rowCount() == 0
    j.grab()


def test_botao_da_etapa_analise(qtbot, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    ed, projeto, _m = quatro(FORCAS)
    j = JanelaPrincipal(QSettings(str(tmp_path / "pref.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)                               # destruída no fim: viva, o filtro do Esc dela engole o Esc dos testes seguintes
    assert j.registro.implementado("analise.interacao_solo") and j.abrir_interacao_solo() is None
    j.projeto = projeto
    janela_ = j.abrir_interacao_solo(lambda: mc.calcular(projeto, ed, resolver(FORCAS)))
    janela_.processar()
    assert janela_.tabela_blocos.rowCount() == 1
    janela_.botao_agregar.click()
    assert valor(projeto, ed, ise.BASE_PORTICO) == mbl.DISCRETIZADA
    janela_.close()
    j.pilha_configuracoes.setClean()
    j.close()


def test_avisos_do_portico_tiram_o_verde(app):
    ed, projeto, j = janela()
    base = resolver(FORCAS)
    j.calcular = lambda: mc.calcular(projeto, ed, lambda p, e: (*base(p, e)[:3], ["VENTO-X: grelha fora da transferência", "DESAPRUMO: θa"]))
    j.processar()
    assert "avisos do pórtico" in j.estado.text() and "Pórtico: grelha fora" in j.avisos.text() and "θa" not in j.avisos.text()


def test_modelo_mudado_fora_vence_o_resultado(app):
    ed, projeto, j = janela()
    j.processar()
    projeto.registrar_alteracao()                                    # nada do que o cálculo lê mudou
    j.conferir_modelo()
    assert "atende" in j.estado.text()
    j.botao_agregar.click()                                          # agregar não vence o resultado
    projeto.registrar_alteracao()
    j.conferir_modelo()
    assert "atende" in j.estado.text()
    ed.pavimentos[0].blocos[0].altura *= 2.0
    projeto.registrar_alteracao()
    j.conferir_modelo()
    assert "modelo mudou" in j.estado.text()
    j.processar()
    assert "atende" in j.estado.text()
    ed.pavimentos[0].sondagens[0].nspt[3] = (4.0, 50.0)
    projeto.registrar_alteracao()
    j.conferir_modelo()
    assert "modelo mudou" in j.estado.text()


def test_criterio_mudado_fora_nao_se_perde(app):
    ed, projeto, j = janela()
    j.processar()
    j.voltas.setValue(2)                                             # mexido aqui, sem processar
    criterio(projeto, ed, "portico_molas_vertical_minimo", 0.5)      # mudado na central de critérios
    projeto.registrar_alteracao()
    j.conferir_modelo()
    assert j.fatores["portico_molas_vertical_minimo"].value() == 0.5 and j.voltas.value() == 2 and "Processar" in j.estado.text()
    j.processar()
    assert valor(projeto, ed, "portico_molas_vertical_minimo") == 0.5 and valor(projeto, ed, "portico_molas_iteracoes") == 2


def test_desagregar_devolve_a_base_anterior(app):
    ed, projeto, j = janela()
    projeto.criterios.append(Criterio(ise.BASE_PORTICO, 1.0, "escritório"))
    projeto.criterios[:] = [c for c in projeto.criterios if not (c.chave == ise.BASE_PORTICO and c.escopo == "edifício")]
    j.botao_agregar.click()
    j.botao_agregar.click()
    assert valor(projeto, ed, ise.BASE_PORTICO) == 1.0


def test_armadura_e_relatorio(app, tmp_path):
    """SE.8a: a aba da armadura e o PDF, com as molas e a armadura que a janela mostra; resultado vencido não vira relatório."""
    from pypdf import PdfReader
    _ed, projeto, j = janela()
    assert not j.botao_relatorio.isEnabled()
    j.processar()
    e = j.modelo.elementos[0]
    j.abas.setCurrentIndex(3)
    assert j.modelo.armadura(e.id, 0).texto in j.texto_armadura.text() and j.tabela_armadura.rowCount() > 10
    folhas = j.gravar_relatorio(str(tmp_path / "r.pdf"))
    leitor = PdfReader(tmp_path / "r.pdf")
    texto = " ".join(" ".join(p.extract_text() for p in leitor.pages).split())
    assert folhas == len(leitor.pages) and "Interação solo-estrutura" in texto and "Bloco B1" in texto
    assert un.formatar_numero(j.modelo.fuste(e.id, 0).nos[3].kz / KN_POR_TF, 0) in texto
    assert "TQS" not in texto
    j.voltas.setValue(3)
    assert not j.botao_relatorio.isEnabled()


def test_tensoes_e_bacia_nas_abas(app):
    """SE.8b: as duas abas só calculam à vista e seguem a estaca, a combinação e as molas escolhidas."""
    from estructo.fundacoes.interacao import bacia as ba
    from estructo.fundacoes.interacao import tensoes as te
    _ed, _projeto, j = janela()
    j.processar()
    [e] = j.modelo.elementos
    assert j.tabela_tensoes.rowCount() == 0 and j.bacia.pilares.rowCount() == 0
    j.abas.setCurrentWidget(j.aba_tensoes)
    j.tabela_estacas.selectRow(2)
    t = te.da_estaca(j.modelo, e.id, 2)
    assert j.tabela_tensoes.rowCount() == len(t.trechos) + 1 and e.estacas[2].nome in j.texto_tensoes.text()
    assert linha(j.tabela_tensoes, 0)[2] == un.formatar_numero(t.trechos[0].atrito / KN_POR_TF, 2)
    j.abas.setCurrentWidget(j.bacia)
    b = ba.calcular(j.modelo)
    assert linha(j.bacia.pilares, 0)[:3] == ["P1", "B1 (bloco)", un.formatar_numero(1000 * b.pilares[0].ponto.w, 1)] and j.bacia.distorcoes.rowCount() == 0
    assert j.bacia.mapa.maximo == pytest.approx(1000 * b.maximo)
    j.combinacao.setCurrentIndex(j.combinacao.findData("ELU2"))
    assert "Na ELU2" in j.bacia.texto.text() and j.bacia.mapa.maximo == pytest.approx(1000 * ba.calcular(j.modelo, "ELU2").maximo)
    j.resize(1300, 800)
    j.grab()
    j.modelo = None
    j._mostrar()
    assert j.bacia.pilares.rowCount() == 0 and j.bacia.mapa.radier is None
