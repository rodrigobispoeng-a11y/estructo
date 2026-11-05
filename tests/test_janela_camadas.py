"""D.2: janela de tabelas de camadas (importar por tipo, mostrar, gravar por usuário)."""
from PySide6.QtCore import QSettings

from estructo_ui import preferencias as pref
from estructo_ui.janelas.camadas import JanelaCamadas
from tests.test_camadas import ARMADURAS, FORMAS


def _arquivos(tmp_path):
    f, a = tmp_path / "LAYERST-formas.DAT", tmp_path / "LAYERST-armaduras.DAT"
    f.write_bytes(FORMAS.encode("cp1252"))
    a.write_bytes(ARMADURAS.encode("cp1252"))
    return str(f), str(a)


def test_importa_cada_tipo_na_sua_aba(qtbot, tmp_path):
    formas, armaduras = _arquivos(tmp_path)
    j = JanelaCamadas({})
    qtbot.addWidget(j)
    assert "Nenhuma tabela" in j.abas["formas"].resumo.text()
    assert not j.barra.botao_aplicar.isEnabled()
    assert j.importar("formas", formas) and j.importar("armaduras", armaduras)
    assert j.abas["formas"].resumo.text().startswith("7 regras, 5 camadas de destino")
    t = j.abas["armaduras"].tabela
    assert [t.item(r, 0).text() for r in range(t.rowCount())] == ["2", "6", "14"]   # ordenado por nível
    assert t.item(1, 1).text() == "FERRO"
    assert "60, 61, 62" in j.abas["formas"].tabela.item(4, 1).toolTip()
    assert j.barra.botao_aplicar.isEnabled()


def test_arquivo_invalido_nao_entra(qtbot, tmp_path):
    ruim = tmp_path / "ruim.DAT"
    ruim.write_text("VIGAS,1,0\r\n", encoding="utf-8")
    j = JanelaCamadas({})
    qtbot.addWidget(j)
    assert not j.importar("formas", str(ruim))
    assert "formas" not in j.tabelas


def test_gravacao_por_usuario_ida_e_volta(tmp_path):
    from estructo.desenho import camadas as cm
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    tabelas = {"armaduras": cm.ler_texto(ARMADURAS, "armaduras", "D:/x/LAYERST.DAT")}
    pref.gravar_tabelas_camadas(c, tabelas)
    lidas = pref.ler_tabelas_camadas(QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat))
    assert set(lidas) == {"armaduras"} and lidas["armaduras"].camada(6) == "FERRO"
    assert lidas["armaduras"].origem == "D:/x/LAYERST.DAT"
    pref.gravar_tabelas_camadas(c, {})
    assert pref.ler_tabelas_camadas(c) == {}


def test_janela_principal_grava_tabelas(qtbot, monkeypatch, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    formas, _ = _arquivos(tmp_path)
    jp = JanelaPrincipal(QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(jp)
    monkeypatch.setattr(JanelaCamadas, "exec", lambda self: (self.importar("formas", formas), 1)[1])
    jp.registro.executar("programa.camadas")
    assert pref.ler_tabelas_camadas(jp.configuracoes)["formas"].camada(6) == "PILHACH"
