"""D.2N: menu superior Ferramentas (FER-01).

Oráculo: docs/interface/PEDIDOS-07-11-2026.md, linha FER-01 (pedido do Eng. Rodrigo): compactar e
restaurar um modelo; editor de folhas do modelo; editor de listagens do modelo; editor de modelos
de carimbo, de notas e de blocos de detalhes típicos. Compactar e restaurar funcionam desde o H.5
(G.15); os outros informam "em construção" até os gates (G.6, G.10).
"""
import pytest
from PySide6.QtCore import QSettings

from estructo_ui.comandos import FORA_DAS_ETAPAS, MENU_FERRAMENTAS, RegistroComandos
from estructo_ui.janela_principal import JanelaPrincipal

ROTULOS = ["Compactar modelo", "Restaurar modelo", "Editor de folhas do modelo",
           "Editor de listagens do modelo", "Modelos de carimbo", "Modelos de notas",
           "Blocos de detalhes típicos"]


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_menu_ao_lado_do_arquivo(janela):
    linha = janela.barra_topo.layout()
    indices = [linha.indexOf(w) for w in (janela.barra_topo.arquivo, janela.barra_topo.ferramentas)]
    assert indices[1] == indices[0] + 1
    assert janela.barra_topo.ferramentas.text() == "Ferramentas"
    assert janela.barra_topo.ferramentas.menu() is janela.menu_ferramentas


def test_itens_e_separadores(janela):
    acoes = janela.menu_ferramentas.actions()
    assert [a.text() for a in acoes if not a.isSeparator()] == ROTULOS
    # compactar/restaurar | folhas/listagens | carimbos/notas/blocos
    assert [i for i, a in enumerate(acoes) if a.isSeparator()] == [2, 5]


@pytest.mark.parametrize("id_", [i for i in MENU_FERRAMENTAS if i and i not in ("ferramentas.compactar",
                                                                                "ferramentas.restaurar")])
def test_cada_item_informa_em_construcao(janela, qtbot, id_):
    assert not janela.registro.implementado(id_)
    with qtbot.waitSignal(janela.registro.emConstrucao) as sinal:
        next(a for a in janela.menu_ferramentas.actions() if a.text() == janela.registro.obter(id_).rotulo).trigger()
    assert sinal.args == [id_]
    assert "construção" in janela.statusBar().currentMessage().lower()


def test_comandos_fora_das_etapas_e_na_busca(qapp, tmp_path):
    r = RegistroComandos(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    for id_ in filter(None, MENU_FERRAMENTAS):
        c = r.obter(id_)
        assert c.etapa == FORA_DAS_ETAPAS and c.caminho == "Ferramentas"
    assert r.pesquisar("backup")[0].id in {"ferramentas.compactar", "ferramentas.restaurar"}
    assert [c.id for c in r.pesquisar("carimbo")][0] == "ferramentas.carimbos"


def test_compactar_e_restaurar_pela_janela(janela, tmp_path, monkeypatch):
    """H.5: os dois comandos funcionam (o oráculo do conteúdo está em test_arquivo_projeto)."""
    from PySide6.QtWidgets import QMessageBox

    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from tests.test_elementos_fisicos import _modelo
    assert janela.registro.implementado("ferramentas.compactar")
    assert janela.registro.implementado("ferramentas.restaurar")
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, _modelo())
    janela.definir_projeto(proj, str(tmp_path / "p.estr"))
    assert janela.salvar_projeto()
    (tmp_path / "p-resultados").mkdir()
    (tmp_path / "p-resultados" / "r.npy").write_bytes(b"resultado")
    pacote = janela.compactar_modelo(str(tmp_path / "envio.estr"), "completo")
    assert pacote is not None
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    assert janela.restaurar_modelo(str(pacote))
    assert (tmp_path / "envio-resultados" / "r.npy").is_file()
    assert janela.projeto == proj and janela.caminho_projeto == str(pacote)
    assert "(Completo)" in janela.lista_comandos.item(janela.lista_comandos.count() - 1).text()


def test_compactar_abre_o_seletor_de_conteudo(janela, tmp_path, monkeypatch):
    """FER-02 (pedido de 09/11/2026): o seletor abre com Backup, Envio e Completo; a escolha vale
    para o arquivo e fica lembrada; Backup não leva os resultados."""
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo import arquivo as arq
    from estructo_ui.janelas.compactar import DialogoCompactar
    from tests.test_elementos_fisicos import _modelo
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, _modelo())
    janela.definir_projeto(proj, str(tmp_path / "p.estr"))
    assert janela.salvar_projeto()
    (tmp_path / "p-resultados").mkdir()
    (tmp_path / "p-resultados" / "r.npy").write_bytes(b"resultado")
    vistos = []

    def escolher(dialogo):
        vistos.append({c: b.text() for c, b in dialogo.opcoes.items()})
        assert dialogo.opcoes["backup"].isChecked()               # padrão: o menor
        dialogo.opcoes["completo"].setChecked(True)
        return True
    monkeypatch.setattr(DialogoCompactar, "exec", escolher)
    pacote = janela.compactar_modelo(str(tmp_path / "c.estr"))
    assert vistos == [{"backup": "Backup", "envio": "Envio para conferência", "completo": "Completo"}]
    assert arq.conteudo_compactado(pacote) == "completo"
    assert [p.name for p in arq.restaurar(pacote, tmp_path / "r1")] == ["r.npy"]

    def lembrado(dialogo):
        assert dialogo.opcoes["completo"].isChecked()             # a última escolha volta marcada
        dialogo.opcoes["backup"].setChecked(True)
        return True
    monkeypatch.setattr(DialogoCompactar, "exec", lembrado)
    pacote = janela.compactar_modelo(str(tmp_path / "b.estr"))
    assert arq.conteudo_compactado(pacote) == "backup"
    assert arq.restaurar(pacote, tmp_path / "r2") == []
    janela.configuracoes.setValue("compactar/conteudo", "removida")
    assert DialogoCompactar(janela, "removida").conteudo() == "backup"   # escolha que não existe mais
    monkeypatch.setattr(DialogoCompactar, "exec", lambda dialogo: False)     # Cancelar
    assert janela.compactar_modelo(str(tmp_path / "x.estr")) is None
    assert not (tmp_path / "x.estr").exists()
