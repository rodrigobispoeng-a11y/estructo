"""IU.F35 (11/12/2026, «tudo quase instantâneo»): a cópia de recuperação de uma obra grande parava a tela ~10 s a cada
5 min (OBRA-7: `para_dicionario` + JSON de 180 MB na linha da interface). Agora o JSON de cada documento de desenho fica
guardado entre cópias, «incompleto» vem da validação do último comando e o arquivo é gravado noutra linha.

Oráculo: o texto do caminho antigo, `json.dumps(para_dicionario(projeto), ensure_ascii=False, indent=2,
allow_nan=False)`, byte a byte, antes e depois de mexer nos documentos; e o projeto lido de volta da cópia."""
from __future__ import annotations

import gc
import json

from estructo.modelo import Edificio
from estructo.modelo import arquivo_provisorio as ap
from estructo.modelo import comandos as cm
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import _montar


def _antigo(projeto) -> str:
    return json.dumps(ap.para_dicionario(projeto), ensure_ascii=False, indent=2, allow_nan=False)


def test_texto_igual_ao_antigo_com_documentos_guardados():
    projeto, ed, _folha, hist, s1, _executar = _montar()
    outro = Edificio(nome="Anexo")                        # dois edifícios: a marca do 2º fica noutro recuo de lista
    outro.documentos = [_doc("A1"), _doc("A2")]
    outro.documentos[0].nome = "texto com\nquebra de linha e \"aspas\""
    projeto.edificios.append(outro)
    memo = {}
    assert ap.para_texto(projeto, memo_textos=memo) == _antigo(projeto)
    assert len(memo) == len(ed.documentos) + 2
    guardados = {k: v[2] for k, v in memo.items()}
    assert ap.para_texto(projeto, memo_textos=memo) == _antigo(projeto)        # 2ª vez: do texto guardado
    assert {k: v[2] for k, v in memo.items()} == guardados
    # documento novo no lugar de outro (objeto novo): refeito na hora
    outro.documentos[1] = _doc("A3")
    assert ap.para_texto(projeto, memo_textos=memo) == _antigo(projeto)
    # comando que mexe em documento: a janela renova o memorando (mesma regra do `memo_documentos`)
    g = hist.geracao_documentos
    hist.executar(cm.alterar(ed, s1.id, nome="S1 novo"))
    assert hist.geracao_documentos == g + 1
    memo.clear()
    assert ap.para_texto(projeto, memo_textos=memo) == _antigo(projeto)
    assert ap.para_texto(projeto) == _antigo(projeto)                            # sem memorando: o caminho inteiro
    assert ap.para_texto(projeto, memo_textos=memo, incompleto=projeto.incompleto()) == _antigo(projeto)


def test_marca_dentro_de_um_texto_do_projeto_cai_no_caminho_inteiro():
    projeto, ed, *_ = _montar()
    ed.documentos[0].nome = ap._MARCA_DOCUMENTO.format(0, 0)    # um texto igual à marca não pode virar documento
    assert ap.para_texto(projeto, memo_textos={}) == _antigo(projeto)


def test_sem_documentos_e_coletor_de_volta():
    projeto, ed, *_ = _montar()
    ed.documentos.clear()
    antes = gc.isenabled()
    try:
        for ligado in (True, False):                      # o coletor volta como estava
            gc.enable() if ligado else gc.disable()
            assert ap.para_texto(projeto, memo_textos={}) == _antigo(projeto)
            assert gc.isenabled() is ligado
    finally:
        gc.enable() if antes else gc.disable()


def test_salvar_em_pedacos_grava_o_mesmo_texto(tmp_path):
    projeto, *_ = _montar()
    destino = ap.salvar(projeto, tmp_path / "p.estructo.json", memo_textos={})
    assert destino.read_text(encoding="utf-8") == _antigo(projeto)
    assert ap.abrir(destino).obra.nome == projeto.obra.nome


def test_janela_grava_em_segundo_plano_o_mesmo_arquivo(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import Criterio, Obra, Projeto
    from estructo_ui import preferencias as pref
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.criterios import SubstituirCriterios
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("Obra F35")))
    jp.pilha_desfazer.push(SubstituirCriterios(jp.projeto, [Criterio("gama_c", 1.5)], jp.projeto.norma))
    # botão do mouse apertado (arrasto no meio): a cópia espera
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.MouseButton.LeftButton))
    assert jp.salvar_recuperacao(segundo_plano=True) is None
    assert not jp.caminho_recuperacao().exists()
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.MouseButton.NoButton))
    copia = jp.salvar_recuperacao(segundo_plano=True)
    jp._esperar_gravacao_recuperacao()
    assert copia.read_text(encoding="utf-8") == _antigo(jp.projeto)
    jp._apagar_recuperacao()                              # o salvar espera a gravação antes de apagar
    assert not copia.exists()
