"""D.2.2: janela "Camadas CAD (exportação)" — importar LAYERST.DAT por tipo de desenho.

Só arquivos SINTÉTICOS de tests/dados/ (o LAYERST.DAT real do escritório nunca entra no
repositório). QSettings no formato ini dentro do tmp_path (conftest); diálogos neutralizados.
"""
import hashlib
import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QMessageBox

from estructo.exportacao.camadas_tqs import TabelaAusente, TipoDesenho
from estructo_ui.camadas_cad import CamadasCad
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas import camadas_cad as modulo_janela
from estructo_ui.janelas.camadas_cad import (
    COL_P_LINHA, COL_P_SITUACAO, COL_R_CAMADA, COL_R_COR, COL_R_NIVEL, COL_R_OBS, JanelaCamadasCad, caixa_confirmar,
)
from estructo_ui.preferencias import OrigemTabelaCamadas, Preferencias
from estructo_ui.ribbon import COMANDO_CAMADAS_CAD
from estructo_ui.tema.aci import hex_aci, rgb_aci, texto_aci

DADOS = Path(__file__).parent / "dados"
FORMAS = DADOS / "camadas_formas_sintetico.dat"
ARMADURAS = DADOS / "camadas_armaduras_sintetico.dat"
INVALIDO = DADOS / "camadas_invalido_sintetico.dat"


@pytest.fixture(autouse=True)
def perguntas(monkeypatch):
    """A caixa de confirmação nunca abre de verdade: por padrão responde "não" (o botão padrão).
    O teste que precisa do "sim" põe `perguntas.estado["resposta"] = True`."""
    class Perguntas(list):
        pass
    feitas = Perguntas()
    estado = {"resposta": False}

    def confirmar_falso(pai, titulo, texto, rotulo_sim, rotulo_nao="Cancelar"):
        feitas.append((titulo, texto, rotulo_sim))
        return estado["resposta"]
    monkeypatch.setattr(modulo_janela, "confirmar", confirmar_falso)
    feitas.estado = estado
    return feitas


def _hash(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


@pytest.fixture
def configuracoes(tmp_path):
    return QSettings(str(tmp_path / "prefs.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def camadas(configuracoes):
    c = CamadasCad(Preferencias(configuracoes))
    c.carregar()
    return c


@pytest.fixture
def janela(qtbot, camadas):
    j = JanelaCamadasCad(camadas)
    qtbot.addWidget(j)
    return j


def _sessao_nova(configuracoes) -> CamadasCad:
    """Outra abertura do programa: QSettings relido do arquivo, tabelas relidas do disco."""
    c = CamadasCad(Preferencias(QSettings(configuracoes.fileName(), QSettings.Format.IniFormat)))
    c.carregar()
    return c


def _textos(tabela, coluna):
    return [tabela.item(i, coluna).text() for i in range(tabela.rowCount())]


# --- estado inicial ------------------------------------------------------------------------------
def test_sem_tabelas_abas_por_tipo_e_estado_com_icone(janela):
    assert [janela.abas.tabText(i) for i in range(janela.abas.count())] == [
        "Formas (sem tabela)", "Armaduras (sem tabela)"]
    for pagina in janela.paginas.values():
        assert pagina.regras.rowCount() == 0 and pagina.problemas.rowCount() == 0
        assert pagina.estado.nome_icone == "info" and "Nenhuma tabela" in pagina.estado.texto.text()
        assert not pagina.botao_remover.isEnabled() and not pagina.botao_reler.isEnabled()
    assert janela.camadas.tabelas().tabelas == {}


# --- importar cada tipo --------------------------------------------------------------------------
def test_importar_formas_mostra_regras_cor_e_codificacao(janela, camadas, configuracoes):
    antes = _hash(FORMAS)
    assert janela.importar(TipoDesenho.FORMAS, str(FORMAS))
    pagina = janela.paginas[TipoDesenho.FORMAS]
    assert janela.abas.currentIndex() == 0
    # 10 regras válidas (as duas linhas vazias são ignoradas), na ordem do arquivo
    assert pagina.regras.rowCount() == 10
    assert _textos(pagina.regras, COL_R_CAMADA)[:3] == ["FX_BORDA", "FX_APOIO", "FX_TRACEJADO"]
    assert _textos(pagina.regras, COL_R_NIVEL)[:3] == ["11", "23", "17"]
    # cor ACI: número (e nome quando houver) + amostra; nunca só a cor
    cor = pagina.regras.item(0, COL_R_COR)
    assert cor.text() == "52" and not cor.icon().isNull()
    # destino com vários níveis é indicado em texto
    i_degrau = _textos(pagina.regras, COL_R_CAMADA).index("FX_DEGRAU")
    assert "3 níveis (40, 41, 42)" in pagina.regras.item(i_degrau, COL_R_OBS).text()
    # codificação usada e a nota da detecção (arquivo sintético em cp1252)
    assert "cp1252" in pagina.codificacao.texto.text() and pagina.codificacao.nome_icone == "info"
    assert pagina.estado.nome_icone == "ok" and "10 regra(s)" in pagina.estado.texto.text()
    assert janela.abas.tabText(0) == "Formas (10 regras)"
    # domínio: tabela escolhida pelo tipo; armaduras continua ausente
    tabelas = camadas.tabelas()
    assert tabelas.camada_cad(TipoDesenho.FORMAS, 6) == "FX_COMPARTILHADO"
    with pytest.raises(TabelaAusente):
        tabelas.para(TipoDesenho.ARMADURAS)
    # só o caminho vai para as preferências; o arquivo não foi alterado
    assert Preferencias(configuracoes).ler_camadas_cad() == {
        TipoDesenho.FORMAS: OrigemTabelaCamadas(TipoDesenho.FORMAS, str(FORMAS.absolute()), "")}
    assert _hash(FORMAS) == antes


def test_importar_armaduras_pelo_tipo_escolhido_no_dialogo(janela, camadas, monkeypatch):
    vistos = []

    def escolher(pai, titulo, pasta, filtro):
        vistos.append(titulo)
        return str(ARMADURAS), ""
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(escolher))
    janela.tipo.setCurrentIndex(1)                      # Armaduras
    assert janela.abas.currentIndex() == 1              # a aba acompanha o tipo escolhido
    janela.botao_importar.click()
    assert vistos == ["Importar LAYERST.DAT — tabela de armaduras"]
    pagina = janela.paginas[TipoDesenho.ARMADURAS]
    assert pagina.regras.rowCount() == 5
    assert pagina.regras.item(0, COL_R_CAMADA).text() == "AX_BARRA"
    # o nível 6 tem significados diferentes por tipo (13.5): só armaduras foi importada
    assert camadas.tabelas().camada_cad(TipoDesenho.ARMADURAS, 6) == "AX_BARRA"
    assert not camadas.tabelas().tem(TipoDesenho.FORMAS)
    assert janela.paginas[TipoDesenho.FORMAS].regras.rowCount() == 0


def test_dialogo_cancelado_nao_muda_nada(janela, camadas):
    assert janela.importar(TipoDesenho.FORMAS) is False        # conftest: diálogo "cancelado"
    assert camadas.estado(TipoDesenho.FORMAS).origem is None


def test_codificacao_escolhida_pelo_usuario_fica_registrada(janela, camadas, configuracoes):
    janela.codificacao.setCurrentIndex(janela.codificacao.findData("cp1252"))
    assert janela.importar(TipoDesenho.FORMAS, str(FORMAS))
    texto = janela.paginas[TipoDesenho.FORMAS].codificacao.texto.text()
    assert "Codificação usada: cp1252" in texto and "Windows (cp1252)" in texto
    assert Preferencias(configuracoes).ler_camadas_cad()[TipoDesenho.FORMAS].codificacao == "cp1252"
    assert _sessao_nova(configuracoes).estado(TipoDesenho.FORMAS).leitura.codificacao == "cp1252"


# --- problemas da leitura ------------------------------------------------------------------------
def test_arquivo_com_erros_pergunta_e_nao_adota_sem_confirmar(janela, camadas, perguntas):
    assert janela.importar(TipoDesenho.FORMAS, str(INVALIDO)) is False
    assert camadas.estado(TipoDesenho.FORMAS).origem is None
    assert janela.paginas[TipoDesenho.FORMAS].regras.rowCount() == 0
    assert [p[0] for p in perguntas] == ["Linhas recusadas"]


def test_caixa_de_confirmacao_em_portugues_com_nao_como_padrao(qtbot):
    caixa, sim = caixa_confirmar(None, "Linhas recusadas", "texto", "Usar 3 regra(s) válida(s)", "Cancelar")
    qtbot.addWidget(caixa)
    assert [b.text() for b in caixa.buttons()] == ["Usar 3 regra(s) válida(s)", "Cancelar"]
    assert caixa.defaultButton() is not sim and caixa.escapeButton() is caixa.defaultButton()


def test_problemas_listados_com_linha_icone_e_mensagem(janela, camadas, perguntas):
    perguntas.estado["resposta"] = True
    antes = _hash(INVALIDO)
    assert janela.importar(TipoDesenho.FORMAS, str(INVALIDO))
    assert "linha(s) recusada(s)" in perguntas[0][1] and perguntas[0][2] == "Usar 3 regra(s) válida(s)"
    leitura = camadas.estado(TipoDesenho.FORMAS).leitura
    pagina = janela.paginas[TipoDesenho.FORMAS]
    assert pagina.problemas.rowCount() == len(leitura.problemas) == len(leitura.erros) + len(leitura.avisos)
    assert leitura.erros and leitura.avisos
    for i, p in enumerate(leitura.problemas):
        assert pagina.problemas.item(i, COL_P_LINHA).text() == str(p.linha)
        situacao = pagina.problemas.item(i, COL_P_SITUACAO)
        assert not situacao.icon().isNull()
        assert situacao.text().startswith("Erro" if p.gravidade == "erro" else "Aviso")
    # linhas citadas: 2 (3 campos) e 3 (5 campos) recusadas; 15 (fx_ok, mesma camada com cor diferente) aviso
    erros = {p.linha for p in leitura.erros}
    assert {2, 3} <= erros and 15 in {p.linha for p in leitura.avisos}
    assert _textos(pagina.regras, COL_R_CAMADA) == ["FX_OK", "fx_ok", "FX_FIM"]
    assert pagina.estado.nome_icone == "erro" and "recusada" in pagina.estado.texto.text()
    assert "erro(s)" in pagina.grupo_problemas.title()
    # selecionar o aviso seleciona a regra da mesma linha
    i_aviso = next(i for i, p in enumerate(leitura.problemas) if p.linha == 15)
    pagina.problemas.selectRow(i_aviso)
    assert pagina.regras.selectionModel().selectedRows()[0].row() == 1
    assert "aviso na leitura" in pagina.regras.item(1, COL_R_OBS).text()
    assert _hash(INVALIDO) == antes


def test_arquivo_sem_regra_valida_e_recusado(janela, camadas, tmp_path, monkeypatch):
    mensagens = []
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: mensagens.append(a[2])))
    ruim = tmp_path / "LIXO.DAT"
    ruim.write_bytes(b"sem virgula\r\nA,B,C,D\r\n")
    assert janela.importar(TipoDesenho.ARMADURAS, str(ruim)) is False
    assert "nenhuma regra válida" in mensagens[0] and "linha 1" in mensagens[0]
    assert camadas.estado(TipoDesenho.ARMADURAS).origem is None


# --- persistência e reabertura --------------------------------------------------------------------
def test_caminho_persiste_e_tabela_e_relida_na_proxima_sessao(janela, configuracoes):
    janela.importar(TipoDesenho.FORMAS, str(FORMAS))
    janela.importar(TipoDesenho.ARMADURAS, str(ARMADURAS))
    outra = _sessao_nova(configuracoes)
    assert outra.estado(TipoDesenho.FORMAS).em_uso and outra.estado(TipoDesenho.ARMADURAS).em_uso
    assert outra.tabelas().camada_cad(TipoDesenho.FORMAS, 6) == "FX_COMPARTILHADO"
    assert outra.tabelas().camada_cad(TipoDesenho.ARMADURAS, 6) == "AX_BARRA"
    # nada do conteúdo do arquivo nas preferências: só caminho e codificação
    texto_ini = Path(configuracoes.fileName()).read_text(encoding="utf-8")
    assert "FX_BORDA" not in texto_ini and "AX_BARRA" not in texto_ini


def test_arquivo_sumido_ao_reabrir_vira_aviso_sem_excecao(qtbot, configuracoes, tmp_path):
    copia = tmp_path / "LAYERST_COPIA.DAT"
    shutil.copy(FORMAS, copia)
    c = CamadasCad(Preferencias(configuracoes))
    c.adotar(c.ler(TipoDesenho.FORMAS, str(copia)))
    copia.unlink()
    outra = _sessao_nova(configuracoes)                 # não lança
    estado = outra.estado(TipoDesenho.FORMAS)
    assert not estado.em_uso and "Arquivo não encontrado" in estado.aviso
    assert not outra.tabelas().tem(TipoDesenho.FORMAS)
    assert any("não encontrado" in a for a in outra.avisos())
    # a preferência fica: o arquivo pode voltar (rede, pendrive)
    assert TipoDesenho.FORMAS in Preferencias(configuracoes).ler_camadas_cad()
    j = JanelaCamadasCad(outra)
    qtbot.addWidget(j)
    pagina = j.paginas[TipoDesenho.FORMAS]
    assert pagina.estado.nome_icone == "aviso" and "não encontrado" in pagina.estado.texto.text()
    assert j.abas.tabText(0) == "Formas (arquivo não encontrado)"
    assert pagina.botao_reler.isEnabled() and pagina.botao_remover.isEnabled()
    # o arquivo volta: Reler
    shutil.copy(FORMAS, copia)
    pagina.botao_reler.click()
    assert pagina.regras.rowCount() == 10 and pagina.estado.nome_icone == "ok"


def test_preferencia_estragada_e_ignorada_com_aviso(configuracoes):
    configuracoes.setValue("preferencias/camadas_cad/formas/caminho", "relativo/LAYERST.DAT")
    configuracoes.setValue("preferencias/camadas_cad/armaduras/caminho", str(ARMADURAS.absolute()))
    configuracoes.setValue("preferencias/camadas_cad/armaduras/codificacao", "latin-9")
    configuracoes.sync()
    c = _sessao_nova(configuracoes)
    assert c.estado(TipoDesenho.FORMAS).origem is None
    assert c.estado(TipoDesenho.ARMADURAS).em_uso
    assert c.estado(TipoDesenho.ARMADURAS).origem.codificacao == ""
    assert sorted(c.preferencias.corrigidas_camadas) == ["camadas_cad/armaduras/codificacao",
                                                         "camadas_cad/formas/caminho"]
    assert len(c.avisos()) == 2


# --- remover --------------------------------------------------------------------------------------
def test_remover_pergunta_e_nao_apaga_o_arquivo(janela, camadas, configuracoes, perguntas):
    janela.importar(TipoDesenho.ARMADURAS, str(ARMADURAS))
    antes = _hash(ARMADURAS)
    pagina = janela.paginas[TipoDesenho.ARMADURAS]
    pagina.botao_remover.click()                        # não confirma (padrão)
    assert camadas.estado(TipoDesenho.ARMADURAS).em_uso
    assert perguntas[-1][0] == "Remover tabela" and "não é apagado" in perguntas[-1][1]
    perguntas.estado["resposta"] = True
    pagina.botao_remover.click()
    assert camadas.estado(TipoDesenho.ARMADURAS).origem is None
    assert pagina.regras.rowCount() == 0 and janela.abas.tabText(1) == "Armaduras (sem tabela)"
    assert Preferencias(configuracoes).ler_camadas_cad() == {}
    assert _sessao_nova(configuracoes).tabelas().tabelas == {}
    assert ARMADURAS.is_file() and _hash(ARMADURAS) == antes


# --- janela principal: comando no registro, ribbon e abertura ---------------------------------------
def test_comando_no_ribbon_detalhamento_e_abre_a_janela(qtbot, monkeypatch):
    principal = JanelaPrincipal()
    qtbot.addWidget(principal)
    comando = principal.registro.obter(COMANDO_CAMADAS_CAD)
    assert (comando.aba, comando.grupo, comando.rotulo) == ("Detalhamento", "Exportação CAD",
                                                           "Camadas CAD (exportação)")
    assert principal.registro.implementado(COMANDO_CAMADAS_CAD)
    assert COMANDO_CAMADAS_CAD in principal.ribbon.botoes
    assert any(c.id == COMANDO_CAMADAS_CAD for c in principal.registro.pesquisar("camadas cad"))
    abertas = []

    def exec_falso(self):
        abertas.append(self)
        assert self.importar(TipoDesenho.FORMAS, str(FORMAS))
        return 1
    monkeypatch.setattr(JanelaCamadasCad, "exec", exec_falso)
    principal.registro.executar(COMANDO_CAMADAS_CAD)
    assert abertas and abertas[0].windowTitle() == "Camadas CAD (exportação)"
    assert principal.camadas_cad.tabelas().tem(TipoDesenho.FORMAS)
    # preferência de interface: não mexe no desfazer
    assert principal.pilha_desfazer.count() == 0


def test_janela_principal_rele_na_abertura_e_avisa_arquivo_sumido(qtbot, tmp_path):
    from estructo_ui import janela_principal as jp
    copia = tmp_path / "LAYERST_SUMIRA.DAT"
    shutil.copy(ARMADURAS, copia)
    primeira = JanelaPrincipal()
    qtbot.addWidget(primeira)
    primeira.camadas_cad.adotar(primeira.camadas_cad.ler(TipoDesenho.ARMADURAS, str(copia)))
    segunda = JanelaPrincipal(jp.configuracoes_do_usuario())
    qtbot.addWidget(segunda)
    assert segunda.camadas_cad.tabelas().camada_cad(TipoDesenho.ARMADURAS, 6) == "AX_BARRA"
    copia.unlink()
    terceira = JanelaPrincipal()
    qtbot.addWidget(terceira)
    assert not terceira.camadas_cad.tabelas().tem(TipoDesenho.ARMADURAS)
    assert "não encontrado" in terceira.statusBar().currentMessage()


# --- amostra de cor ACI ----------------------------------------------------------------------------
@pytest.mark.parametrize("indice, rgb", [(1, (255, 0, 0)), (5, (0, 0, 255)), (10, (255, 0, 0)),
                                         (11, (255, 127, 127)), (12, (204, 0, 0)), (18, (76, 0, 0)),
                                         (40, (255, 191, 0)), (250, (51, 51, 51)), (255, (255, 255, 255))])
def test_paleta_aci_aproximada(indice, rgb):
    # regra pública da paleta: matiz em passos de 15°, brilhos 100/80/60/50/30 %, ímpar = meia saturação
    assert rgb_aci(indice) == rgb
    assert hex_aci(indice).startswith("#") and len(hex_aci(indice)) == 7


def test_texto_aci_tem_numero_e_nome():
    assert texto_aci(1) == "1 (vermelho)" and texto_aci(7) == "7 (branco/preto)" and texto_aci(61) == "61"
    for invalido in (0, 256, True):
        with pytest.raises(ValueError):
            rgb_aci(invalido)
