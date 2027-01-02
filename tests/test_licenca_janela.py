"""G15.4 (D-923): entrar, gerenciador de licenças, portão da abertura e fim da licença com o programa aberto.

O site é o falso de tests/test_licenca.py (mesmas respostas de `estructocalc-site/app/licenca_estructo.py`, assinadas
com a semente do TEST 1 da RFC 8032). Capturas em docs/capturas/G15.4-*.png.
"""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QMessageBox
from test_licenca import MAQ, PUBLICA_B64, SERIE, SiteFalso, _t

from estructo.licenca import modo
from estructo.licenca.comprovante import Estado
from estructo.licenca.servico import Licenca

# capturas só quando pedidas (ESTRUCTO_CAPTURAS=docs/capturas); na suíte a imagem é desenhada e descartada
CAPTURAS = Path(os.environ["ESTRUCTO_CAPTURAS"]) if os.environ.get("ESTRUCTO_CAPTURAS") else None


def _licenca(tmp_path, relogio, site=None, **kw):
    site = site or SiteFalso(lambda: relogio[0], **kw)
    return Licenca(pasta=tmp_path / "lic", chave_publica=PUBLICA_B64, exigir=True, id_maquina=MAQ,
                   nome_maquina="NOTE-RODRIGO", versao="0.1.900", agora=lambda: relogio[0], decorrido=lambda: 0.0, cliente_site=site), site


@pytest.fixture
def janela(qtbot, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    return j


def _capturar(widget, nome):
    widget.adjustSize()
    imagem = widget.grab()
    assert not imagem.isNull()
    if CAPTURAS is not None:
        CAPTURAS.mkdir(parents=True, exist_ok=True)
        imagem.save(str(CAPTURAS / nome))


def test_comando_no_menu_arquivo_com_icone_e_dica(janela):
    from estructo_ui.dicas_em_construcao import DICAS_GERAIS
    assert janela.registro.implementado("programa.licenca")
    textos = [a.text() for a in janela.menu_arquivo.actions()]
    assert textos.index("Licença") == textos.index("Sobre o Estructo") - 1
    assert "programa.licenca" in DICAS_GERAIS


def test_ids_livres_em_leitura_existem(janela):
    ids = {c.id for c in janela.registro.todos()}
    assert modo.COMANDOS_LIVRES <= ids, modo.COMANDOS_LIVRES - ids
    for prefixo in modo.PREFIXOS_LIVRES:
        assert any(i.startswith(prefixo) for i in ids), prefixo


@pytest.fixture
def relogio():
    return [_t("2026-11-29T03:00:00Z")]


def _instalada(tmp_path, relogio):
    lic, site = _licenca(tmp_path, relogio)
    lic.entrar("eng@exemplo.com", "certa")
    lic.instalar(SERIE)
    return lic, site


def _janela_licenca(qtbot, lic, pai=None, **kw):
    from estructo_ui.janelas.licenca import JanelaLicenca
    dialogo = JanelaLicenca(lic, pai, **kw)
    qtbot.addWidget(dialogo)
    return dialogo


def _entrar(dialogo, senha="certa"):
    dialogo.email.setText("eng@exemplo.com")
    dialogo.senha.setText(senha)
    dialogo.entrar()
    dialogo.esperar()


def test_entrar_escolher_a_licenca_instalar_e_ok(tmp_path, qtbot, relogio):
    lic, _ = _licenca(tmp_path, relogio)
    d = _janela_licenca(qtbot, lic, portao=True)
    assert d.paginas.currentWidget() is d.pagina_entrar and not d.botao_ok.isEnabled()
    _capturar(d, "G15.4-1-entrar.png")
    _entrar(d, "errada")
    assert "senha incorretos" in d.mensagem.text() and d.senha.text() == ""
    _entrar(d)
    assert d.paginas.currentWidget() is d.pagina_licencas
    assert [d.tabela.item(0, j).text() for j in range(4)] == [SERIE, "Disponível", "—", "31/12/2027"]
    assert d.botao_instalar.isEnabled() and not d.botao_ok.isEnabled() and not d.botao_desinstalar.isEnabled()
    assert not d.botao_testar.isVisibleTo(d)              # quem tem licença no cadastro não testa
    _capturar(d, "G15.4-2-disponivel.png")
    d.botao_instalar.click()
    d.esperar()
    assert d.tabela.item(0, 1).text() == "Instalada" and "(este)" in d.tabela.item(0, 2).text()
    assert d.botao_ok.isEnabled() and not d.botao_instalar.isEnabled() and d.tarja.property("aviso") == "ok"
    _capturar(d, "G15.4-3-instalada.png")


def test_sem_licenca_no_cadastro_habilita_o_teste(tmp_path, qtbot, relogio):
    lic, site = _licenca(tmp_path, relogio, com_licenca=False)
    d = _janela_licenca(qtbot, lic, portao=True)
    _entrar(d)
    assert d.sem_licencas.isVisibleTo(d) and d.botao_testar.isEnabled() and not d.botao_instalar.isVisibleTo(d)
    _capturar(d, "G15.4-4-teste-de-15-dias.png")
    d.botao_testar.click()
    d.esperar()
    assert "restam 15 dias" in d.rotulo_estado.text() and d.botao_ok.isEnabled()
    relogio[0] += timedelta(days=16)
    site.teste = "usado"
    lic2, _ = _licenca(tmp_path, relogio, site)
    d = _janela_licenca(qtbot, lic2, portao=True)
    _entrar(d)
    assert not d.botao_testar.isEnabled() and not d.botao_ok.isEnabled() and "teste terminou" in d.rotulo_motivo.text()


def test_instalar_licenca_aberta_em_outro_computador_pergunta(tmp_path, qtbot, relogio, monkeypatch):
    from estructo_ui.janelas import licenca as tela
    lic, site = _licenca(tmp_path, relogio)
    site.instaladas, site.aberta_em = {"b" * 64: "PC-ESCRITORIO"}, "PC-ESCRITORIO"
    d = _janela_licenca(qtbot, lic, portao=True)
    _entrar(d)
    respostas, perguntas = ["sair", "aqui"], []
    monkeypatch.setattr(tela, "perguntar_em_uso", lambda em_uso, *a, **k: perguntas.append(em_uso["computador"]) or respostas.pop(0))
    for ativa in (False, True):
        d.botao_instalar.click()
        d.esperar()
        assert (d.situacao.estado == Estado.ATIVA) is ativa
    assert perguntas == ["PC-ESCRITORIO"] * 2


@pytest.mark.parametrize("botao,resposta", [(0, "aqui"), (1, "gerenciar"), (2, "sair")])
def test_pergunta_de_qual_computador_fica(qtbot, botao, resposta):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.licenca import perguntar_em_uso

    em_uso = {"computador": "PC-ESCRITORIO", "conectado": botao != 2, "livre_em": "2026-11-30T15:00:00Z"}

    def clicar():
        caixa = QApplication.activeModalWidget()
        assert "PC-ESCRITORIO" in caixa.text()
        if botao == 0:
            _capturar(caixa, "G15.4-5-em-uso.png")
        if botao == 2:
            assert "30/11 às" in caixa.informativeText()
            _capturar(caixa, "G15.4-7-presa-sem-internet.png")
        caixa.buttons()[[b.text()[:4] for b in caixa.buttons()].index(("Usar", "Gere", "Sair")[botao])].click()
    QTimer.singleShot(50, clicar)
    assert perguntar_em_uso(em_uso, None) == resposta


def test_portao_da_abertura(tmp_path, qtbot, relogio, monkeypatch):
    from estructo_ui.janelas import licenca as tela
    from estructo_ui.principal.licenca import abrir_com_licenca
    perguntas = []
    monkeypatch.setattr(tela, "resolver_licenca", lambda lic, motivo="": perguntas.append((lic.em_uso.get("computador", ""), motivo)) or False)
    lic, _ = _licenca(tmp_path, relogio)
    assert abrir_com_licenca(licenca=lic) is None and perguntas == [("", "")]
    lic, site = _instalada(tmp_path, relogio)
    relogio[0] += timedelta(days=5)
    assert abrir_com_licenca(licenca=lic) is lic and len(perguntas) == 1       # com internet volta sem perguntar
    site.aberta_em = "NOTE"
    assert abrir_com_licenca(licenca=lic) is None and perguntas[-1][0] == "NOTE"


def test_escolher_usar_aqui_assume_a_licenca(tmp_path, qtbot, relogio, monkeypatch):
    from estructo_ui.janelas import licenca as tela
    lic, site = _instalada(tmp_path, relogio)
    site.aberta_em = "NOTE"
    with pytest.raises(Exception, match="NOTE"):
        lic.renovar()
    monkeypatch.setattr(tela, "perguntar_em_uso", lambda *a, **k: "sair")
    assert not tela.resolver_licenca(lic)
    monkeypatch.setattr(tela, "perguntar_em_uso", lambda *a, **k: "aqui")
    monkeypatch.setattr(tela, "REPETIR_PEDIDO_S", 0.05)
    site.demora = 2                                       # o outro computador só para no terceiro pedido
    assert tela.resolver_licenca(lic) and site.aberta_em == "" and lic.situacao().estado == Estado.ATIVA


def test_outro_computador_sem_internet_nao_cede_a_licenca(tmp_path, qtbot, relogio, monkeypatch):
    from estructo_ui.janelas import licenca as tela
    lic, site = _instalada(tmp_path, relogio)
    site.aberta_em, site.demora = "NOTE", None
    with pytest.raises(Exception, match="NOTE"):
        lic.renovar()
    respostas, vistos = ["aqui", "sair"], []
    monkeypatch.setattr(tela, "perguntar_em_uso", lambda em_uso, *a, **k: vistos.append(em_uso["conectado"]) or respostas.pop(0))
    assert not tela.resolver_licenca(lic) and vistos == [False, False]
    assert lic.situacao().estado == Estado.SEM_ATIVACAO


def test_espera_o_outro_computador_parar(qtbot):
    from estructo_ui.janelas.licenca import EsperaLicenca
    espera = EsperaLicenca(lambda: None, "PC-ESCRITORIO", None)
    qtbot.addWidget(espera)
    espera.show()
    _capturar(espera, "G15.4-6-esperando.png")
    qtbot.waitUntil(lambda: espera.erro is not None)      # sem conexão: para de esperar
    assert not espera.conseguiu


def test_sem_internet_avisa_e_ao_fim_das_24_horas_para(janela, tmp_path, qtbot, relogio, monkeypatch):
    lic, site = _instalada(tmp_path, relogio)
    janela.iniciar_licenca(lic)
    site.fora_do_ar = True
    assert not janela.botao_licenca.isVisibleTo(janela)
    terminou = []
    monkeypatch.setattr(janela, "_licenca_terminou", terminou.append)
    relogio[0] += timedelta(hours=19)
    janela.conferir_licenca()
    janela.esperar_renovacao()
    assert "fecha em 5 h" in janela.botao_licenca.text() and janela.botao_licenca.property("aviso") == "ambar"
    relogio[0] += timedelta(hours=4, minutes=20)
    janela.conferir_licenca()
    avisos = [a for a in janela.findChildren(QMessageBox) if a.isVisible()]
    assert len(avisos) == 1 and "menos de 1 hora" in avisos[0].text() and not avisos[0].isModal()
    avisos[0].close()
    relogio[0] += timedelta(hours=1)
    janela.conferir_licenca()
    assert janela.modo_leitura and len(terminou) == 1
    executados = []
    janela.registro.definir_acao("modelagem.pilar", lambda: executados.append("pilar"))
    janela.registro.definir_acao("ferramentas.medir", lambda: executados.append("medir"))
    with qtbot.waitSignal(janela.registro.bloqueadoPelaLicenca):
        janela.registro.executar("modelagem.pilar")
    janela.registro.executar("ferramentas.medir")
    assert executados == ["medir"] and janela._executar_dominio(object()) is False


def test_perdeu_a_vez_com_o_programa_aberto(janela, tmp_path, qtbot, relogio, monkeypatch):
    from estructo_ui.janelas import licenca as tela
    lic, site = _instalada(tmp_path, relogio)
    janela.iniciar_licenca(lic)
    respostas, fechou = ["aqui", "sair"], []
    monkeypatch.setattr(tela, "perguntar_em_uso", lambda *a, **k: respostas.pop(0))
    monkeypatch.setattr(janela, "close", lambda: fechou.append(True))
    for continua in (True, False):
        site.aberta_em = "NOTE"
        janela._renovada_em = float("-inf")
        janela.conferir_licenca()
        janela.esperar_renovacao()
        assert janela.modo_leitura is not continua and bool(fechou) is not continua


def test_arquivo_licenca_com_o_programa_aberto(janela, tmp_path, qtbot, relogio, monkeypatch):
    lic, _ = _instalada(tmp_path, relogio)
    janela.iniciar_licenca(lic)
    janela.abrir_licenca()
    d = janela.janela_licenca
    assert d.sem_internet.isVisibleTo(d)
    d.sem_internet.click()
    assert lic.reservar
    _capturar(d, "G15.4-8-arquivo-licenca.png")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    d.botao_desinstalar.click()
    d.esperar()
    assert d.tabela.item(0, 1).text() == "Disponível" and janela.modo_leitura
    d.botao_trocar.click()
    assert lic.sessao == "" and d.paginas.currentWidget() is d.pagina_entrar
    d.close()


def test_copia_de_desenvolvimento_nao_pede_licenca(janela, tmp_path):
    lic = Licenca(pasta=tmp_path, chave_publica=PUBLICA_B64, exigir=False, id_maquina=MAQ)
    janela.iniciar_licenca(lic)
    assert not janela.modo_leitura and janela.janela_licenca is None
    janela.registro.executar("programa.licenca")
    assert janela.janela_licenca.tarja.property("aviso") == "info"
    assert not janela.janela_licenca.paginas.isVisibleTo(janela.janela_licenca)
