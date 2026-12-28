"""Revisão das telas (26/12/2026): o editor de lajes protendidas não perde medida nem hiperestático sem edição, desfaz no
pavimento dele e não usa grelha de um modelo que já mudou. Oráculo: o próprio modelo antes e depois."""
from __future__ import annotations

import pytest
import shiboken6

from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl


def _trabalhar_em(j, pav):
    combo = j.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(pav.id))
    assert j.pavimento_atual == pav.id


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto_exemplo())
    ed = j._edificio_de_trabalho()
    _trabalhar_em(j, next(p for p in ed.pavimentos if p.lajes))
    editor = j.abrir_lajes_protendidas()
    yield j, ed, editor
    if shiboken6.isValid(editor):                   # a janela principal, ao fechar, já fecha o editor
        editor.close()


def _rpu(editor):
    c = editor.pavimento.lajes[0].contorno
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    my = round((min(ys) + max(ys)) / 2, 2)
    assert editor.criar_rpu_com([(min(xs) + 0.5, my), (max(xs) - 0.5, my)])
    return editor.pavimento.rpus[-1]


def test_desfazer_do_editor_e_do_pavimento_dele(janela):
    j, ed, editor = janela
    outro = next(p for p in ed.pavimentos if p.id != editor.pavimento.id)
    _trabalhar_em(j, outro)
    n = len(outro.rpus)
    assert j._executar_dominio(cm.criar(ed, pl.RegiaoProtensaoUniforme(nome="RPU 9", pontos=[(0, 0), (4, 0)]), outro.id))
    _rpu(editor)                                    # com o outro pavimento na tela principal
    editor.desfazer()
    assert editor.pavimento.rpus == [] and len(outro.rpus) == n + 1
    editor.desfazer()                               # nada mais no pavimento do editor
    assert len(outro.rpus) == n + 1
    editor.refazer()
    assert len(editor.pavimento.rpus) == 1


def test_grelha_refeita_quando_o_modelo_muda(janela, monkeypatch):
    from estructo.vigas import processamento as vp
    j, ed, editor = janela
    real, vezes = vp.resolver_grelha, []
    monkeypatch.setattr(vp, "resolver_grelha", lambda *a, **k: vezes.append(1) or real(*a, **k))
    g = editor.grelha()
    _rpu(editor)
    editor.desfazer()
    editor.refazer()
    assert editor.grelha() is g and len(vezes) == 1           # lançar RPU não muda a grelha
    laje = editor.pavimento.lajes[0]
    assert j._executar_dominio(cm.alterar(ed, laje.id, espessura=laje.espessura + 0.05))
    assert editor.grelha() is not g and len(vezes) == 2


def test_propriedades_da_rpu_sem_edicao_nao_muda_nada(janela):
    from estructo_ui.janelas.lajes_protendidas import DialogoDadosRpu
    _j, _ed, editor = janela
    r = _rpu(editor)
    r.largura, r.perda_estimada, r.hiperestatico_calculado = 1.23456, 0.12345, True
    d = DialogoDadosRpu(r, parent=editor)
    assert editor.alterar_rpu(r, d.valores())
    assert (r.largura, r.perda_estimada, r.hiperestatico_calculado) == (1.23456, 0.12345, True)
    d.nome.setEditText("RPU A")
    assert editor.alterar_rpu(r, d.valores()) and r.nome == "RPU A" and r.hiperestatico_calculado
    d.largura.setValue(150.0)
    assert editor.alterar_rpu(r, d.valores()) and r.largura == 1.5 and not r.hiperestatico_calculado


def test_dados_do_cabo_sem_edicao_voltam_exatos(janela):
    _j, _ed, editor = janela
    c = pl.CaboLaje(forca_p0=281.2345, alongamento_inicio=33.337, alongamento_fim=1.234)
    v = editor.dialogo_dados_cabos([c]).valores()
    assert (v["forca_p0"], v["alongamento_inicio"], v["alongamento_fim"]) == (281.2345, 33.337, 1.234)


def test_abscissa_mostrada_com_duas_casas_volta_exata(janela):
    from estructo_ui.janelas.lajes_protendidas import DialogoValores
    d = DialogoValores("Faixa", (("x inicial (m)", 1.2345, 0.0, 7.1239, 2), ("x final (m)", 7.1239, 0.0, 7.1239, 2)), None)
    assert d.valores() == [1.2345, 7.1239]
    d.caixas[0].setValue(2.0)
    assert d.valores() == [2.0, 7.1239]


def test_delete_nao_apaga_o_que_nao_aparece(janela):
    _j, _ed, editor = janela
    r = _rpu(editor)
    meio = pl._ponto_medio(r.pontos)
    assert editor.area.objeto_no_ponto(*meio) is r
    editor.alternar_camada("rpu", False)
    assert editor.area.objeto_no_ponto(*meio) is None
    c = pl.CaboLaje(direcao=pl.DIRECOES[0], pontos=list(r.pontos))
    editor.pavimento.cabos_laje.append(c)
    editor.area.selecionada = c
    editor.escolher_direcao(pl.DIRECOES[1])
    assert editor.area.selecionada is None
