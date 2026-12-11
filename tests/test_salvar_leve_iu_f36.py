"""IU.F36 (11/12/2026, «tudo quase instantâneo»): o Ctrl+S de uma obra grande refazia o texto de todos os documentos de
desenho (OBRA-7: 62 de 76 MB de texto, `asdict` + JSON de tudo a cada salvar, 3,5 s). Agora o texto de cada documento
fica guardado entre salvamentos, com a regra da cópia de recuperação (IU.F35) e do `memo_documentos`.

Oráculo: a linha do edifício pelo caminho antigo, escrita aqui à mão (`asdict` do edifício sem pavimentos e pilares,
JSON compacto com chaves em ordem), e o arquivo inteiro gravado sem memorando, byte a byte."""
from __future__ import annotations

import gc
import json
from dataclasses import asdict

from estructo.modelo import Edificio
from estructo.modelo import arquivo
from estructo.modelo import comandos as cm
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import _montar


def _linha_antiga(e) -> str:
    bruto = asdict(e)
    bruto.pop("pavimentos")
    bruto.pop("pilares")
    return json.dumps(bruto, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _confere(projeto, memo) -> None:
    linhas = arquivo._linhas(projeto, memo)
    assert {k: v[1] for k, v in linhas["edificios"].items()} == {(e.id,): _linha_antiga(e) for e in projeto.edificios}
    assert linhas == arquivo._linhas(projeto)


def test_linhas_iguais_ao_antigo_com_documentos_guardados():
    projeto, ed, _folha, hist, s1, _executar = _montar()
    outro = Edificio(nome="Anexo")
    outro.documentos = [_doc("A1"), _doc("A2")]
    outro.documentos[0].nome = "texto com\nquebra de linha, \"aspas\" e \x00 nulo"
    projeto.edificios.append(outro)
    memo = {}
    _confere(projeto, memo)
    assert len(memo) == len(ed.documentos) + 2
    guardados = {k: v[1] for k, v in memo.items()}
    _confere(projeto, memo)                                   # 2ª vez: do texto guardado
    assert {k: v[1] for k, v in memo.items()} == guardados
    outro.documentos[1] = _doc("A3")                          # objeto novo no lugar de outro: refeito na hora
    _confere(projeto, memo)
    # comando num documento: revisão nova, só o texto dele é refeito (o memorando continua o mesmo)
    doc = next(d for d in ed.documentos if d.id == s1.id)
    outros = {k: v for k, v in memo.items() if v[0] is not doc}
    dif = hist.executar(cm.alterar(ed, s1.id, nome="S1 novo"))
    _confere(projeto, memo)
    assert {k: v for k, v in memo.items() if v[0] is not doc} == outros
    assert memo[id(doc)][2].count('"S1 novo"') == 1
    hist.desfazer()                                           # o desfazer devolve a revisão e o conteúdo antigos
    _confere(projeto, memo)
    hist.refazer()
    _confere(projeto, memo)
    assert dif is not None


def test_marca_dentro_de_um_texto_do_projeto_cai_no_caminho_inteiro():
    projeto, ed, *_ = _montar()
    ed.documentos[0].nome = arquivo._MARCA_DOCUMENTO.format(1)
    ed.nome = arquivo._MARCA_DOCUMENTO.format(0)
    _confere(projeto, {})


def test_sem_documentos_e_coletor_de_volta():
    projeto, ed, *_ = _montar()
    ed.documentos.clear()
    antes = gc.isenabled()
    try:
        for ligado in (True, False):
            gc.enable() if ligado else gc.disable()
            _confere(projeto, {})
            assert gc.isenabled() is ligado
    finally:
        gc.enable() if antes else gc.disable()


def test_arquivo_igual_byte_a_byte_e_lido_de_volta(tmp_path):
    projeto, *_ = _montar()
    memo = {}
    sem = arquivo.salvar(projeto, tmp_path / "sem.estr")
    com = arquivo.salvar(projeto, tmp_path / "com.estr", memo)
    de_novo = arquivo.salvar(projeto, tmp_path / "de-novo.estr", memo)
    assert com.read_bytes() == sem.read_bytes() == de_novo.read_bytes()
    lido = arquivo.abrir(com)
    assert [d.nome for d in lido.edificios[0].documentos] == [d.nome for d in projeto.edificios[0].documentos]


def test_janela_salva_com_o_texto_guardado(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui import preferencias as pref
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto, ed, _folha, hist, s1, _executar = _montar()
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto, str(tmp_path / "obra.estr"))
    assert jp.salvar_projeto(silencioso=True)
    memo = jp.memo_textos_documentos("estr")
    assert len(memo) == len(ed.documentos)
    assert memo is not jp.memo_textos_documentos()             # a cópia de recuperação guarda outro texto
    jp._executar_dominio(cm.alterar(ed, s1.id, nome="S1 novo"))
    assert jp.memo_textos_documentos("estr") is memo            # comando em documento: só o texto dele é refeito
    assert jp.salvar_projeto(silencioso=True)
    assert (tmp_path / "obra.estr").read_bytes() == arquivo.salvar(jp.projeto, tmp_path / "ref.estr").read_bytes()
    assert any(d.nome == "S1 novo" for d in arquivo.abrir(tmp_path / "obra.estr").edificios[0].documentos)


def test_aquecer_prepara_aos_poucos_o_mesmo_texto():
    projeto, ed, *_ = _montar()
    ed.documentos += [_doc(f"X{k}") for k in range(5)]
    memo = {}
    vezes = 0
    while True:                                               # sem tempo: um documento por vez
        pronto = arquivo.aquecer_textos(projeto, memo, limite_s=-1.0)
        vezes += 1
        assert len(memo) == vezes
        if pronto:
            break
    assert vezes == len(ed.documentos)
    assert len(memo) == len(ed.documentos)
    guardados = dict(memo)
    _confere(projeto, memo)
    assert memo == guardados                                  # o salvar achou tudo pronto, igual


def test_janela_prepara_os_textos_com_a_tela_parada(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication

    from estructo_ui import preferencias as pref
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto, ed, *_ = _montar()
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto, str(tmp_path / "obra.estr"))
    jp.memo_textos_documentos("estr").clear()
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.MouseButton.LeftButton))
    jp._preparar_textos_do_salvar()                           # arrasto no meio: não mexe
    assert jp.memo_textos_documentos("estr") == {}
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.MouseButton.NoButton))
    jp._preparar_textos_do_salvar()
    assert len(jp.memo_textos_documentos("estr")) == len(ed.documentos)
    assert jp.temporizador_textos.interval() == jp.INTERVALO_TEXTOS_PRONTOS_MS
    assert jp.salvar_projeto(silencioso=True)
    assert (tmp_path / "obra.estr").read_bytes() == arquivo.salvar(jp.projeto, tmp_path / "ref.estr").read_bytes()


def test_salvar_de_novo_sem_mudanca_nao_refaz_a_miniatura(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui import preferencias as pref
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto, ed, _folha, _hist, s1, _executar = _montar()
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto, str(tmp_path / "obra.estr"))
    assert jp.salvar_projeto(silencioso=True)
    jp._miniaturas_pedidas.clear()
    assert jp.salvar_projeto(silencioso=True)                 # nada mudou: o 3D dos Recentes fica como está
    assert ("edificio", ed.id) not in jp._miniaturas_pedidas
    jp._executar_dominio(cm.alterar(ed, s1.id, nome="S1 novo"))
    assert jp.salvar_projeto(silencioso=True)                 # mudou: refaz
    assert ("edificio", ed.id) in jp._miniaturas_pedidas
