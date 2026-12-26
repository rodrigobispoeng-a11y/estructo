"""G15.2 (D-920): janela Arquivo › Licença, primeira abertura e modo de leitura e emissão na janela principal.

O site é o falso de tests/test_licenca.py (mesmas respostas de `estructocalc-site/app/licenca_estructo.py`, assinadas
com a semente do TEST 1 da RFC 8032). Capturas em docs/capturas/G15.2-*.png.
"""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from test_licenca import MAQ, PUBLICA_B64, SiteFalso, _t

from estructo.licenca import modo
from estructo.licenca.comprovante import Estado, Modo
from estructo.licenca.servico import Licenca

# capturas só quando pedidas (ESTRUCTO_CAPTURAS=docs/capturas); na suíte a imagem é desenhada e descartada
CAPTURAS = Path(os.environ["ESTRUCTO_CAPTURAS"]) if os.environ.get("ESTRUCTO_CAPTURAS") else None


def _licenca(tmp_path, relogio, site=None):
    site = site or SiteFalso(lambda: relogio[0])
    return Licenca(pasta=tmp_path / "lic", chave_publica=PUBLICA_B64, exigir=True, id_maquina=MAQ,
                   nome_maquina="NOTE-RODRIGO", versao="0.1.900", agora=lambda: relogio[0], cliente_site=site), site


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


def test_primeira_abertura_sem_ativacao_fica_em_leitura_e_emissao(janela, tmp_path, qtbot):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, _ = _licenca(tmp_path, relogio)
    janela.iniciar_licenca(lic, perguntar=False)
    assert janela.modo_leitura and janela.botao_licenca.isVisibleTo(janela)
    assert "LEITURA E EMISSÃO" in janela.botao_licenca.text()
    janela.resize(1366, 768)
    _capturar(janela.statusBar(), "G15.2-barra-de-estado-leitura.png")
    executados = []
    janela.registro.definir_acao("modelagem.pilar", lambda: executados.append("pilar"))
    janela.registro.definir_acao("ferramentas.medir", lambda: executados.append("medir"))
    with qtbot.waitSignal(janela.registro.bloqueadoPelaLicenca):
        janela.registro.executar("modelagem.pilar")
    janela.registro.executar("ferramentas.medir")
    assert executados == ["medir"]
    assert "Arquivo › Licença" in janela.statusBar().currentMessage()
    assert janela._executar_dominio(object()) is False       # nem chega a validar a diferença


def test_ativar_pela_janela_libera_a_edicao(janela, tmp_path, qtbot):
    from estructo_ui.janelas.licenca import JanelaLicenca
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, _ = _licenca(tmp_path, relogio)
    janela.iniciar_licenca(lic, perguntar=False)
    dialogo = JanelaLicenca(lic, janela, primeira=True, ao_mudar=janela.aplicar_licenca)
    qtbot.addWidget(dialogo)
    assert dialogo.botao_fechar.text() == "Continuar em leitura e emissão"
    assert dialogo.tarja.property("aviso") == "erro"
    _capturar(dialogo, "G15.2-primeira-abertura.png")
    dialogo.email.setText("eng@exemplo.com")
    dialogo.senha.setText("errada")
    dialogo.ativar()
    dialogo.esperar()
    assert "senha incorretos" in dialogo.mensagem.text() and dialogo.senha.text() == ""
    _capturar(dialogo, "G15.2-senha-errada.png")
    dialogo.senha.setText("certa")
    dialogo.ativar()
    dialogo.esperar()
    assert dialogo.situacao.estado == Estado.ATIVA and dialogo.tarja.property("aviso") == "ok"
    assert not janela.modo_leitura and not janela.botao_licenca.isVisibleTo(janela)
    assert dialogo.campos["email"].text() == "eng@exemplo.com" and dialogo.botao_fechar.text() == "Fechar"
    assert not dialogo.grupo_ativar.isVisibleTo(dialogo) and dialogo.botao_trocar.isVisibleTo(dialogo)
    _capturar(dialogo, "G15.2-licenca-ativa.png")
    dialogo.botao_trocar.click()
    assert dialogo.grupo_ativar.isVisibleTo(dialogo) and dialogo.email.text() == ""


def test_renovacao_silenciosa_na_abertura_e_aviso_de_poucos_dias(janela, tmp_path, qtbot):
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _licenca(tmp_path, relogio)
    lic.ativar("eng@exemplo.com", "certa")
    relogio[0] += timedelta(days=25)                     # 5 dias de tolerância, sem internet
    site.fora_do_ar = True
    lic2, _ = _licenca(tmp_path, relogio, site)
    janela.iniciar_licenca(lic2)
    janela.esperar_renovacao()
    assert not janela.modo_leitura and "5 dia(s)" in janela.botao_licenca.text()
    assert janela.botao_licenca.property("aviso") == "ambar"
    site.fora_do_ar = False                               # internet de volta: renova sozinho e o aviso some
    lic3, _ = _licenca(tmp_path, relogio, site)
    janela.iniciar_licenca(lic3)
    janela.esperar_renovacao()
    assert janela.situacao_licenca.dias_restantes == 30 and not janela.botao_licenca.isVisibleTo(janela)


def test_vencida_e_liberar_computador(janela, tmp_path, qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from estructo_ui.janelas.licenca import JanelaLicenca
    relogio = [_t("2026-11-29T03:00:00Z")]
    lic, site = _licenca(tmp_path, relogio)
    lic.ativar("eng@exemplo.com", "certa")
    relogio[0] += timedelta(days=31)
    site.fora_do_ar = True
    janela.iniciar_licenca(lic, renovar=False)
    assert janela.situacao_licenca.estado == Estado.VENCIDA and janela.modo_leitura
    dialogo = JanelaLicenca(lic, janela, ao_mudar=janela.aplicar_licenca)
    qtbot.addWidget(dialogo)
    assert dialogo.botao_liberar.isVisibleTo(dialogo) and "Passaram os dias" in dialogo.rotulo_motivo.text()
    _capturar(dialogo, "G15.2-vencida-leitura.png")
    site.fora_do_ar = False
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    dialogo.liberar()
    dialogo.esperar()
    assert site.liberadas == [MAQ] and dialogo.situacao.estado == Estado.SEM_ATIVACAO
    assert janela.situacao_licenca.modo == Modo.LEITURA


def test_copia_de_desenvolvimento_nao_pede_licenca(janela, tmp_path):
    lic = Licenca(pasta=tmp_path, chave_publica=PUBLICA_B64, exigir=False, id_maquina=MAQ)
    janela.iniciar_licenca(lic)
    assert not janela.modo_leitura and janela.janela_licenca is None
    janela.registro.executar("programa.licenca")
    assert janela.janela_licenca.tarja.property("aviso") == "info"
    assert not janela.janela_licenca.grupo_ativar.isVisibleTo(janela.janela_licenca)
