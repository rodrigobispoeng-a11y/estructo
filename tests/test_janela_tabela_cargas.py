"""D.2C: janela da biblioteca de cargas (consulta, busca, unidades do perfil, origem, escolha)."""
import pytest
from PySide6.QtCore import QSettings

from estructo.cargas.biblioteca import ler_arquivo
from estructo_ui import preferencias as pref
from estructo_ui.janelas.tabela_cargas import JanelaTabelaCargas
from tests.test_biblioteca_cargas import SINTETICO


@pytest.fixture
def arquivo(tmp_path):
    caminho = tmp_path / "TABELA-TESTE.DAT"
    caminho.write_bytes(SINTETICO.encode("cp1252"))
    return caminho


def _janela(qtbot, biblioteca, perfil="TQS", **kw):
    j = JanelaTabelaCargas(biblioteca, perfil, **kw)
    qtbot.addWidget(j)
    return j


def _linhas(j):
    return [[j.tabela.item(r, k).text() for k in range(j.tabela.columnCount())] for r in range(j.tabela.rowCount())]


def test_sem_biblioteca_explica(qtbot):
    j = _janela(qtbot, None)
    assert "Nenhuma tabela" in j.resumo.text() and j.tabela.rowCount() == 0
    assert not j.botao_remover.isEnabled()


def test_valores_no_perfil_tqs_e_si(qtbot, arquivo):
    b = ler_arquivo(arquivo)
    j = _janela(qtbot, b)
    j.busca.setText("salas")
    # oráculo: 2 kN/m² ÷ 9,80665 = 0,204 tf/m²
    assert _linhas(j) == [["Salas", "0,204", "tf/m²", "por área", "variável"]]
    j.busca.setText("tubo")
    assert _linhas(j)[0][1:3] == ["0,102", "tf/m"]    # 1000 N/m = 1 kN/m = 0,102 tf/m
    si = _janela(qtbot, b, "SI")
    si.busca.setText("salas")
    assert _linhas(si)[0][1:3] == ["2,000", "kN/m²"]


def test_arvore_filtra_tabela_e_categoria(qtbot, arquivo):
    j = _janela(qtbot, ler_arquivo(arquivo))
    assert j.tabela.rowCount() == 10
    raiz = j.arvore.topLevelItem(0)
    uso = raiz.child(3)
    assert uso.text(0) == "Tabela D - Uso (variável)"
    j.arvore.setCurrentItem(uso.child(1))   # Divisórias
    assert [l[0] for l in _linhas(j)] == ["peso próprio < 1,0", "1,0 < peso próprio < 2,0", "algo <= estranho"]
    j.tabela.selectRow(1)
    assert "vale para a faixa 1,0 < peso próprio < 2,0" in j.origem.text()
    assert "Avisos da leitura" in j.avisos.text()


def test_modo_escolha_devolve_carga_e_origem(qtbot, arquivo):
    j = _janela(qtbot, ler_arquivo(arquivo), escolher=True)
    j.busca.setText("pedra c")
    assert j.barra.botao_aplicar.text() == "Escolher" and j.barra.botao_aplicar.isEnabled()
    assert j.carga_escolhida().descricao == "Pedra Ç"
    assert j.origem_escolhida().texto() == "TABELA-TESTE.DAT › Tabela A - Pesos › Pedras › Pedra Ç = 10.5 kN/m3"
    j.busca.setText("nada disso")
    assert not j.barra.botao_aplicar.isEnabled()


def test_importar_invalido_mantem_a_anterior(qtbot, arquivo, tmp_path):
    ruim = tmp_path / "ruim.DAT"
    ruim.write_text("[T],kgf,0\n{C}\nx=1\n", encoding="cp1252")
    j = _janela(qtbot, ler_arquivo(arquivo))
    assert not j.importar(str(ruim))
    assert len(j.biblioteca.cargas()) == 10 and not j.alterado


def test_janela_principal_grava_por_usuario(qtbot, arquivo, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)

    def aceitar(self):
        self.importar(str(arquivo))
        return 1
    monkeypatch.setattr(JanelaTabelaCargas, "exec", aceitar)
    jp.ribbon.botoes["projeto.tabela_cargas"].click()
    gravada = pref.ler_biblioteca_cargas(jp.configuracoes)
    assert len(gravada.cargas()) == 10 and gravada.arquivo == str(arquivo)
    pref.gravar_biblioteca_cargas(jp.configuracoes, None)
    assert pref.ler_biblioteca_cargas(jp.configuracoes) is None
