"""C.12.3b: mapa de isopletas no editor de vento.

Isopletas SINTÉTICAS (`tests/dados/isopletas_sintetico.geojson`, área no oceano, lon 10 a 11): o
teste clica em coordenadas do arquivo mesmo fora do Brasil. UFs do contorno real (Natural Earth):
clique em Brasília → DF. O valor sugerido é sempre comparado com a consulta do domínio
(`MapaIsopletas.consultar`), nunca recalculado aqui. Preferências num QSettings ini do tmp_path
(conftest); diálogos de arquivo neutralizados.
"""
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

from estructo.cargas.isopletas import REGRA_MAIOR, ler_isopletas
from estructo.modelo import Obra, Projeto
from estructo_ui import janela_principal
from estructo_ui.janelas.edificio import JanelaEdificio
from estructo_ui.janelas.vento import JanelaVento, _preferencias_de
from estructo_ui.janelas.vento_mapa import SEM_ARQUIVO, texto_faixa
from estructo_ui.preferencias import Preferencias
from test_janela_vento import _edificio, _preencher, _vento

SINTETICO = Path(__file__).parent / "dados" / "isopletas_sintetico.geojson"
BRASILIA = (-47.8825, -15.7942)
ENTRE_35_E_40 = (10.3, 0.5)     # entre B35 (lon 10,2) e C40 (lon 10,4)
ENTRE_30_E_35 = (10.1, 0.5)
DENTRO_DO_ANEL_40 = (10.7, 0.0)  # anel fechado C40: mesmo valor dos dois lados


def _prefs_do_usuario() -> Preferencias:
    """Outra abertura do programa: QSettings relido do mesmo arquivo isolado (conftest)."""
    c = janela_principal.configuracoes_do_usuario()
    return Preferencias(QSettings(c.fileName(), QSettings.Format.IniFormat))


def _janela(qtbot, vento=None, tamanho=(1366, 768)) -> JanelaVento:
    j = JanelaVento(_edificio(vento))
    qtbot.addWidget(j)
    j.resize(*tamanho)
    j.show()
    j.mostrar_mapa()
    QApplication.processEvents()
    return j


def _clicar(j: JanelaVento, lon: float, lat: float) -> None:
    mapa = j.painel_mapa.mapa
    mapa.enquadrar((lon - 1, lat - 1, lon + 1, lat + 1))
    p = mapa.tela_de(lon, lat).toPoint()
    QTest.mouseClick(mapa, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)


def _importar_pelo_botao(j: JanelaVento, monkeypatch, caminho: Path) -> None:
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(caminho), "")))
    j.painel_mapa.botao_importar.click()


# --- sem arquivo -----------------------------------------------------------------------------
def test_sem_arquivo_mapa_so_com_ufs_e_explicacao(qtbot):
    j = _janela(qtbot)
    p = j.painel_mapa
    assert j.abas.currentWidget() is p and j.abas.tabText(1) == "Mapa de isopletas"
    assert not p.mapa.tem_isopletas() and len(p.contorno.ufs) == 27
    assert p.sem_arquivo.isVisible()
    texto = p.sem_arquivo.text()
    assert SEM_ARQUIVO in texto and "direito autoral" in texto and "exemplar licenciado" in texto
    assert "docs/formatos/isopletas.md</a>" in texto     # link para o formato
    assert p.texto_faixa_rotulo.text() == texto_faixa(None)
    assert "nenhum arquivo importado" in texto_faixa(None) and "regra conservadora D-16" in texto_faixa(None)
    assert not p.erro_importacao.isVisible() and not p.aviso_arquivo.isVisible()
    assert not p.botao_usar.isEnabled() and not p.botao_esquecer.isEnabled()
    assert _prefs_do_usuario().ler_isopletas() is None


def test_clicar_em_brasilia_mostra_df_sem_sugestao_sem_arquivo(qtbot):
    j = _janela(qtbot)
    _clicar(j, *BRASILIA)
    p = j.painel_mapa
    assert p.ponto == pytest.approx(BRASILIA, abs=0.02)   # pixel → grau: erro de meio pixel
    assert p.uf_ponto.sigla == "DF"
    assert "UF: DF (Distrito Federal)" in p.texto_ponto.text()
    assert p.consulta is None and "Sem sugestão" in p.resultado.text()
    assert not p.botao_usar.isEnabled()
    assert p.mapa.marcador == p.ponto
    assert j.v0.valor() is None                          # nada aplicado sozinho


def test_cursor_mostra_uf_sob_o_mouse(qtbot):
    j = _janela(qtbot)
    mapa = j.painel_mapa.mapa
    mapa.enquadrar((BRASILIA[0] - 1, BRASILIA[1] - 1, BRASILIA[0] + 1, BRASILIA[1] + 1))
    q = mapa.tela_de(*BRASILIA)
    QApplication.sendEvent(mapa, QMouseEvent(QEvent.Type.MouseMove, q, mapa.mapToGlobal(q), Qt.MouseButton.NoButton,
                                             Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    assert "DF (Distrito Federal)" in j.painel_mapa.cursor.text()
    assert "lon -47,88" in j.painel_mapa.cursor.text()


# --- importar, clicar, usar ------------------------------------------------------------------
def test_importar_mostra_metadados_e_grava_so_o_caminho(qtbot, monkeypatch):
    j = _janela(qtbot)
    _importar_pelo_botao(j, monkeypatch, SINTETICO)
    p = j.painel_mapa
    m = ler_isopletas(SINTETICO)
    assert p.estado.em_uso and p.mapa.tem_isopletas()
    assert not p.sem_arquivo.isVisible() and not p.erro_importacao.isVisible()
    assert [p.rotulos_meta[k].text() for k in ("norma", "fonte", "digitalizado_por", "data")] == \
        [m.norma, m.fonte, m.digitalizado_por, m.data]
    assert p.rotulos_meta["linhas"].text() == "3 linha(s); valores 30, 35, 40 m/s"
    assert p.texto_faixa_rotulo.text() == texto_faixa("NBR 6123:1988")
    assert "Isopletas do arquivo do escritório (NBR 6123:1988); regra conservadora D-16" in texto_faixa("NBR 6123:1988")
    # só o caminho absoluto vai para as preferências; nada do conteúdo
    c = QSettings(janela_principal.configuracoes_do_usuario().fileName(), QSettings.Format.IniFormat)
    assert _prefs_do_usuario().ler_isopletas() == str(SINTETICO.absolute())
    assert [k for k in c.allKeys() if "isopleta" in k] == ["preferencias/isopletas/caminho"]
    assert "SINTÉTICO" not in Path(c.fileName()).read_text(encoding="utf-8")
    # outra abertura do editor relê o arquivo pelo caminho gravado
    j2 = _janela(qtbot)
    assert j2.painel_mapa.estado.em_uso and j2.painel_mapa.estado.caminho == str(SINTETICO.absolute())


def test_clicar_e_usar_v0_preenche_campo_e_origem(qtbot, monkeypatch):
    j = _janela(qtbot, _vento())
    original = j.vento()
    _importar_pelo_botao(j, monkeypatch, SINTETICO)
    _clicar(j, *ENTRE_35_E_40)
    p = j.painel_mapa
    esperado = ler_isopletas(SINTETICO).consultar(*p.ponto, REGRA_MAIOR)
    assert p.consulta == esperado and esperado.v0 == 40.0
    assert "V0 sugerido: 40 m/s" in p.resultado.text() and esperado.origem in p.origem.text()
    assert p.uf_ponto is None and "fora das UFs" in p.texto_ponto.text()
    assert "mais próxima: 35 m/s" in p.candidatas.text()
    assert j.v0.valor() == 40.0 and j.origem_v0.text() == "isopleta (exemplo)"   # ainda nada aplicado
    assert p.botao_usar.isEnabled()
    _clicar(j, *ENTRE_30_E_35)                           # outro ponto: troca a sugestão
    assert p.consulta.v0 == 35.0
    p.botao_usar.click()                                 # confirmação do usuário
    assert j.v0.valor() == 35.0 and j.v0.editor.text() == "35,0"
    assert j.origem_v0.text() == p.consulta.origem
    assert "hipótese conservadora D-16" in j.origem_v0.text() and "isopletas_sintetico.geojson" in j.origem_v0.text()
    assert "preenchidos no formulário" in p.confirmacao.text()
    v = j.vento()
    assert v.v0 == 35.0 and v.origens["v0"] == p.consulta.origem
    assert v.categoria == original.categoria and v.direcoes == original.direcoes
    assert j.barra.botao_aplicar.isEnabled()             # grava só com o OK
    assert j.edificio.vento == original                  # cópia de trabalho intacta


def test_origem_leva_a_uf_quando_o_ponto_esta_no_brasil(qtbot, tmp_path):
    # arquivo de teste com duas linhas inventadas em volta de Brasília (sintético, não é a norma)
    arq = tmp_path / "iso_df.geojson"
    arq.write_text(SINTETICO.read_text(encoding="utf-8").replace("[[10.2, -1.0], [10.2, 1.0]]",
                                                                  "[[-48.5, -17.0], [-48.5, -14.0]]")
                   .replace("[[10.4, -1.0], [10.4, 1.0]]", "[[-47.0, -17.0], [-47.0, -14.0]]"), encoding="utf-8")
    j = _janela(qtbot)
    assert j.painel_mapa.importar(str(arq))
    _clicar(j, *BRASILIA)
    p = j.painel_mapa
    assert p.consulta.v0 == 40.0 and p.uf_ponto.sigla == "DF"
    assert p.origem_sugerida() == p.consulta.origem + "; UF DF"
    p.usar_v0()
    assert j.origem_v0.text().endswith("; UF DF")


def test_regiao_de_mesmo_valor_nao_sugere(qtbot):
    j = _janela(qtbot, _vento())
    p = j.painel_mapa
    assert p.importar(str(SINTETICO))
    _clicar(j, *DENTRO_DO_ANEL_40)
    assert p.consulta.v0 is None and "mesmo valor 40 m/s" in p.consulta.motivo
    assert "Sem sugestão" in p.resultado.text() and p.consulta.motivo in p.resultado.text()
    assert "D-16" in p.resultado.text()
    assert not p.botao_usar.isEnabled() and not p.usar_v0()
    assert j.v0.valor() == 40.0 and j.origem_v0.text() == "isopleta (exemplo)"


def test_fora_da_cobertura_nao_sugere(qtbot):
    j = _janela(qtbot)
    p = j.painel_mapa
    p.importar(str(SINTETICO))
    _clicar(j, *BRASILIA)                                # longe das linhas sintéticas
    assert p.uf_ponto.sigla == "DF" and p.consulta.v0 is None and "fora da cobertura" in p.consulta.motivo
    assert not p.botao_usar.isEnabled()


# --- arquivo inválido ou sumido ----------------------------------------------------------------
def test_arquivo_invalido_mostra_mensagem_e_nada_muda(qtbot, tmp_path, monkeypatch):
    ruim = tmp_path / "ruim.geojson"
    ruim.write_text('{"type": "FeatureCollection", "features": []}', encoding="utf-8")
    j = _janela(qtbot)
    p = j.painel_mapa
    assert p.importar(str(SINTETICO))
    _importar_pelo_botao(j, monkeypatch, ruim)
    assert p.erro_importacao.isVisible()
    assert "ruim.geojson recusado" in p.texto_erro_importacao.text()
    erros = [p.lista_avisos.item(k).text() for k in range(p.lista_avisos.count())]
    assert erros and all(t.startswith("Erro: ") for t in erros) and any("norma" in t for t in erros)
    assert p.estado.caminho == str(SINTETICO.absolute()) and p.mapa.tem_isopletas()   # o anterior continua
    assert _prefs_do_usuario().ler_isopletas() == str(SINTETICO.absolute())
    lixo = tmp_path / "lixo.geojson"
    lixo.write_bytes(b"\xff\xfe nao e json")
    assert not p.importar(str(lixo)) and "lixo.geojson recusado" in p.texto_erro_importacao.text()


def test_arquivo_sumido_vira_aviso(qtbot, tmp_path):
    copia = tmp_path / "escritorio.geojson"
    copia.write_bytes(SINTETICO.read_bytes())
    _prefs_do_usuario().gravar_isopletas(str(copia))
    copia.unlink()
    j = _janela(qtbot)
    p = j.painel_mapa
    assert not p.estado.em_uso and p.aviso_arquivo.isVisible()
    assert "não encontrado" in p.texto_aviso_arquivo.text() and str(copia) in p.texto_aviso_arquivo.text()
    assert p.sem_arquivo.isVisible() and p.botao_esquecer.isEnabled()
    assert _prefs_do_usuario().ler_isopletas() == str(copia)   # a preferência fica (o arquivo pode voltar)
    p.botao_esquecer.click()
    assert _prefs_do_usuario().ler_isopletas() is None and not p.aviso_arquivo.isVisible()


def test_preferencia_estragada_e_ignorada(qtbot):
    janela_principal.configuracoes_do_usuario().setValue("preferencias/isopletas/caminho", "relativo/iso.geojson")
    prefs = _prefs_do_usuario()
    assert prefs.ler_isopletas() is None and prefs.corrigidas_isopletas == ["isopletas/caminho"]
    with pytest.raises(ValueError):
        prefs.gravar_isopletas("relativo.geojson")
    j = _janela(qtbot)
    assert not j.painel_mapa.estado.em_uso


# --- zoom e arraste ----------------------------------------------------------------------------
def test_roda_aproxima_e_arrastar_move_sem_consultar(qtbot):
    j = _janela(qtbot)
    mapa = j.painel_mapa.mapa
    centro = QPointF(mapa.width() / 2 + 40, mapa.height() / 2 + 20)
    geo_antes = mapa.geo_de(centro)
    escala = mapa.escala
    QApplication.sendEvent(mapa, QWheelEvent(centro, mapa.mapToGlobal(centro), QPoint(0, 0), QPoint(0, 120),
                                             Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                                             Qt.ScrollPhase.NoScrollPhase, False))
    assert mapa.escala == pytest.approx(escala * 1.25)
    assert mapa.geo_de(centro) == pytest.approx(geo_antes)   # zoom no ponto do cursor
    centro_antes = mapa.centro

    def enviar(tipo, pos, botoes):
        QApplication.sendEvent(mapa, QMouseEvent(tipo, pos, mapa.mapToGlobal(pos), Qt.MouseButton.LeftButton,
                                                 botoes, Qt.KeyboardModifier.NoModifier))
    enviar(QEvent.Type.MouseButtonPress, QPointF(100, 100), Qt.MouseButton.LeftButton)
    enviar(QEvent.Type.MouseMove, QPointF(160, 130), Qt.MouseButton.LeftButton)
    enviar(QEvent.Type.MouseButtonRelease, QPointF(160, 130), Qt.MouseButton.NoButton)
    assert mapa.centro != centro_antes and j.painel_mapa.ponto is None    # arrastar não é clique
    j.painel_mapa.findChild(QWidget, "mapa_enquadrar").click()
    assert mapa.centro == pytest.approx(((mapa._limites_contorno[0] + mapa._limites_contorno[2]) / 2,
                                         (mapa._limites_contorno[1] + mapa._limites_contorno[3]) / 2))


# --- integração: preferências da janela principal, OK e desfazer --------------------------------
def test_preferencias_vem_da_janela_principal(qtbot):
    pai = QWidget()
    qtbot.addWidget(pai)
    pai.preferencias = Preferencias(janela_principal.configuracoes_do_usuario())
    filho = QWidget(pai)
    assert _preferencias_de(filho) is pai.preferencias
    assert isinstance(_preferencias_de(None), Preferencias)


def test_v0_do_mapa_grava_com_ok_e_desfaz(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio()])
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto)
    vistos = {}

    def vento_ok(self):
        assert self.painel_mapa.preferencias is jp.preferencias
        _preencher(self)
        self.resize(1366, 768)
        self.show()
        self.botao_mapa.click()
        assert self.abas.currentWidget() is self.painel_mapa
        assert self.painel_mapa.importar(str(SINTETICO))
        _clicar(self, *ENTRE_30_E_35)
        self.painel_mapa.botao_usar.click()
        vistos["origem"] = self.painel_mapa.consulta.origem
        return 1

    def edificio_ok(self):
        assert self.editar_vento()
        return 1
    monkeypatch.setattr(JanelaVento, "exec", vento_ok)
    monkeypatch.setattr(JanelaEdificio, "exec", edificio_ok)
    jp.registro.executar("projeto.edificio")
    v = projeto.edificios[0].vento
    assert v.v0 == 35.0 and v.origens["v0"] == vistos["origem"]
    assert jp.preferencias.ler_isopletas() == str(SINTETICO.absolute())
    assert jp.pilha_desfazer.count() == 1
    jp.pilha_desfazer.undo()
    assert projeto.edificios[0].vento is None
    jp.pilha_desfazer.redo()
    assert projeto.edificios[0].vento.v0 == 35.0
