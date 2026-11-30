"""Versões anteriores, salvamento pausado durante cálculo e nova tentativa quando o arquivo está preso (estabilidade,
28/11/2026)."""
from __future__ import annotations

import os

import pytest
from PySide6.QtCore import QSettings

from estructo.modelo import Criterio, Obra, Projeto
from estructo.modelo import arquivo as arquivo_projeto
from estructo.modelo import arquivo_provisorio as provisorio
from estructo_ui import preferencias as pref
from estructo_ui import versoes as ver


# --- nova tentativa (OneDrive, antivírus) ----------------------------------------------------------
def test_substituir_tenta_de_novo_quando_o_arquivo_esta_preso(tmp_path, monkeypatch):
    origem, destino = tmp_path / "a.tmp", tmp_path / "b.estr"
    origem.write_text("novo")
    destino.write_text("velho")
    real, falhas, esperas = os.replace, [2], []

    def preso(a, b):
        if falhas[0]:
            falhas[0] -= 1
            raise PermissionError(13, "O processo não pode acessar o arquivo porque ele está sendo usado")
        real(a, b)

    monkeypatch.setattr(provisorio.os, "replace", preso)
    provisorio.substituir(origem, destino, dormir=esperas.append)
    assert destino.read_text() == "novo" and len(esperas) == 2


def test_substituir_desiste_e_levanta(tmp_path, monkeypatch):
    def sempre(a, b):
        raise PermissionError(13, "preso")
    monkeypatch.setattr(provisorio.os, "replace", sempre)
    esperas = []
    with pytest.raises(PermissionError):
        provisorio.substituir(tmp_path / "a", tmp_path / "b", tentativas=4, dormir=esperas.append)
    assert len(esperas) == 3


def test_salvar_estr_passa_pela_nova_tentativa(tmp_path, monkeypatch):
    real, falhas = os.replace, [1]

    def preso(a, b):
        if falhas[0]:
            falhas[0] -= 1
            raise PermissionError(13, "preso")
        real(a, b)

    monkeypatch.setattr(provisorio.os, "replace", preso)
    monkeypatch.setattr(provisorio, "ESPERA_SUBSTITUIR_S", 0.0)
    destino = arquivo_projeto.salvar(Projeto(obra=Obra("X")), tmp_path / "x.estr")
    assert arquivo_projeto.abrir(destino).obra.nome == "X" and falhas == [0]
    assert [p.name for p in tmp_path.iterdir()] == ["x.estr"]        # nenhum temporário largado


# --- janela principal -------------------------------------------------------------------------------
def _janela(qtbot, tmp_path, **prefs):
    from estructo_ui.janela_principal import JanelaPrincipal
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec"), **prefs))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    return jp


def _alterar(jp, valor=1.5):
    from estructo_ui.janelas.criterios import SubstituirCriterios
    jp.pilha_desfazer.push(SubstituirCriterios(jp.projeto, [Criterio("gama_c", valor)], jp.projeto.norma))


def test_salvamento_automatico_e_recuperacao_esperam_o_calculo(qtbot, tmp_path, monkeypatch):
    jp = _janela(qtbot, tmp_path)
    jp.definir_projeto(Projeto(obra=Obra("Obra")))
    jp.caminho_projeto = str(tmp_path / "obra.estr")
    assert jp.salvar_projeto()
    _alterar(jp)
    monkeypatch.setattr(jp, "calculo_em_curso", lambda: True)
    assert jp.salvar_automatico() is None and jp.ha_alteracoes()
    assert jp.salvar_recuperacao() is None
    assert jp.salvar_recuperacao(forcar=True) is not None        # a cópia antes do global passa
    monkeypatch.setattr(jp, "calculo_em_curso", lambda: False)
    jp.salvar_automatico()
    assert not jp.ha_alteracoes()


def test_calculo_em_curso_com_janela_modal(qtbot, tmp_path):
    from PySide6.QtWidgets import QDialog
    jp = _janela(qtbot, tmp_path)
    assert not jp.calculo_em_curso()
    d = QDialog(jp)
    d.setModal(True)
    d.show()
    qtbot.waitUntil(lambda: jp.calculo_em_curso(), timeout=2000)
    d.close()


def _com_versoes(qtbot, tmp_path):
    jp = _janela(qtbot, tmp_path, versoes_salvamento=5)
    jp.definir_projeto(Projeto(obra=Obra("V1")))
    jp.caminho_projeto = str(tmp_path / "obra.estr")
    assert jp.salvar_projeto()
    for nome in ("V2", "V3"):                                   # cada gravação automática guarda a anterior
        jp.projeto.obra.nome = nome
        _alterar(jp, 1.4 if nome == "V2" else 1.5)
        assert jp.salvar_automatico() is not None
    assert [n for n, _ in ver.versoes(jp.caminho_projeto)] == [1, 2]
    return jp


def test_janela_lista_as_versoes_da_mais_nova_para_a_mais_velha(qtbot, tmp_path):
    jp = _com_versoes(qtbot, tmp_path)
    vistas = []

    def aceitar(janela):
        vistas.append([janela.lista.topLevelItem(i).text(0) for i in range(janela.lista.topLevelItemCount())])
        return False

    assert jp.abrir_versoes_anteriores(aceitar=aceitar) == 0
    assert vistas == [["0002", "0001"]]


def test_abrir_versao_como_copia_nao_mexe_no_original(qtbot, tmp_path):
    jp = _com_versoes(qtbot, tmp_path)
    original = jp.caminho_projeto

    def aceitar(janela):
        janela.lista.setCurrentItem(janela.lista.topLevelItem(1))     # 0001 = como era o «V1»
        janela._escolher(janela.ABRIR_COPIA)
        return True

    jp.abrir_versoes_anteriores(aceitar=aceitar)
    assert jp.projeto.obra.nome == "V1" and jp.caminho_projeto is None and jp.ha_alteracoes()
    assert arquivo_projeto.abrir(original).obra.nome == "V3"


def test_restaurar_versao_guarda_a_atual_antes(qtbot, tmp_path):
    jp = _com_versoes(qtbot, tmp_path)
    original = jp.caminho_projeto

    def aceitar(janela):
        janela.lista.setCurrentItem(janela.lista.topLevelItem(1))     # 0001 = «V1»
        janela._escolher(janela.RESTAURAR)
        return True

    perguntas = []
    jp.abrir_versoes_anteriores(aceitar=aceitar, confirmar=lambda t: perguntas.append(t) or True)
    assert "versão nova" in perguntas[0]
    assert jp.projeto.obra.nome == "V1" and jp.caminho_projeto == original and not jp.ha_alteracoes()
    assert arquivo_projeto.abrir(original).obra.nome == "V1"
    numeros = ver.versoes(original)
    assert [n for n, _ in numeros] == [1, 2, 3]
    assert arquivo_projeto.abrir(numeros[-1][1]).obra.nome == "V3"      # o que estava antes de restaurar


def test_restaurar_cancelado_nao_muda_nada(qtbot, tmp_path):
    jp = _com_versoes(qtbot, tmp_path)

    def aceitar(janela):
        janela._escolher(janela.RESTAURAR)
        return True

    jp.abrir_versoes_anteriores(aceitar=aceitar, confirmar=lambda t: False)
    assert arquivo_projeto.abrir(jp.caminho_projeto).obra.nome == "V3"
    assert len(ver.versoes(jp.caminho_projeto)) == 2


def test_sem_arquivo_pede_para_salvar(qtbot, tmp_path):
    jp = _janela(qtbot, tmp_path)
    jp.definir_projeto(Projeto(obra=Obra("N")))
    assert jp.abrir_versoes_anteriores(aceitar=lambda j: True) == 0
    assert "salve o projeto primeiro" in jp.statusBar().currentMessage()
