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
    janela.definir_projeto(proj, str(tmp_path / "p.estructo"))
    assert janela.salvar_projeto()
    (tmp_path / "p-resultados").mkdir()
    (tmp_path / "p-resultados" / "r.npy").write_bytes(b"resultado")
    pacote = janela.compactar_modelo(str(tmp_path / "envio.estructo"))
    assert pacote is not None
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    assert janela.restaurar_modelo(str(pacote))
    assert (tmp_path / "envio-resultados" / "r.npy").is_file()
    assert janela.projeto == proj and janela.caminho_projeto == str(pacote)
