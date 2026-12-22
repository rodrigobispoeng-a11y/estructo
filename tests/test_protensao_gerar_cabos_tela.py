"""Botão «Gerar elevação e detalhamento dos cabos» nos editores de vigas e de lajes protendidas (pedido do Eng.
Rodrigo, 11/12/2026): botão grande com ícone, a pergunta sobre preservar as edições manuais e o 3D depois."""
from __future__ import annotations

import pytest

from estructo.protensao import gerar_cabos as gc

from test_lajes_protendidas_editor import _rpu_no_meio, editor  # noqa: F401 (fixture)
from test_protensao_w7_editor_tela import _abrir, janela  # noqa: F401 (fixture)


def test_viga_botao_e_sem_preservar_volta_ao_padrao(janela, qtbot, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QMessageBox
    proj, ed, v, doc, ed_j = _abrir(janela, qtbot)
    botao = ed_j.ribbon.botoes["editor.prot_gerar_cabos"]
    assert botao.text().replace("\n", " ") .startswith("Gerar elevação e detalhamento")
    assert not botao.icon().isNull()
    v.protensao_ajustes, v.cabo_edicoes = {"eixos_extras": [250.0]}, [["ponto", 5.0, 12.0]]
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Cancel)
    assert not ed_j.gerar_cabos_da_viga() and ed_j.protensao_pedido is None       # Cancelar: nada
    assert ed_j.gerar_cabos_da_viga(preservar=True)
    assert ed_j.protensao_pedido == {"tipo": "gerar_cabos", "preservar": True} and ed_j.abrir_3d_depois
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_protensao(ed, doc, ed_j.protensao_pedido)
    assert v.protensao_ajustes == {"eixos_extras": [250.0]}                         # preservado
    assert janela.aplicar_protensao(ed, doc, {"tipo": "gerar_cabos", "preservar": False})
    assert v.protensao_ajustes == {} and v.cabo_edicoes == []                      # padrão dos critérios
    novo = next(d for d in ed.documentos if d.id == doc.id)
    assert novo.aplicacao["protensao"]["cabo_edicoes"] == [] and "modelo_3d" in novo.aplicacao["protensao"]
    janela.pilha_desfazer.undo()                     # o detalhe refeito (no editor, os dois numa macro só)
    janela.pilha_desfazer.undo()                     # os campos da viga
    assert v.cabo_edicoes == [["ponto", 5.0, 12.0]]


def test_laje_botao_gera_cabos_e_detalhe(editor, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QMessageBox
    assert "gerar_detalhe_cabos" in editor.botoes and not editor.botoes["gerar_detalhe_cabos"].icon().isNull()
    assert not editor.gerar_detalhe_cabos(preservar=True, abrir_3d=False)          # sem RPU
    r = _rpu_no_meio(editor)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Cancel)
    assert not editor.gerar_detalhe_cabos(abrir_3d=False)
    assert editor.gerar_detalhe_cabos(preservar=True, abrir_3d=False)
    pav, ed = editor.pavimento, editor.edificio
    assert pav.cabos_laje and all(c.rpu_id == r.id for c in pav.cabos_laje)
    assert sum(c.cotar_elevacao for c in pav.cabos_laje) == 1
    assert any(isinstance(d.aplicacao, dict) and d.aplicacao.get("tipo") == "cabos_laje"
               and d.pavimento_id == pav.id for d in ed.documentos)
    assert gc.TITULO in editor.rodape.text()
    editor.desfazer()                                                              # um Ctrl+Z volta tudo
    assert not pav.cabos_laje
    assert not any(isinstance(d.aplicacao, dict) and d.aplicacao.get("tipo") == "cabos_laje"
                   and d.pavimento_id == pav.id for d in ed.documentos)


def test_viga_sem_cabos_gerados_tem_tarja_que_sai_ao_gerar(janela, qtbot):  # noqa: F811
    """Eng. Rodrigo (11/12/2026): enquanto os cabos não são gerados, a passiva da viga leva a tarja «CABOS NÃO
    GERADOS»; o botão gera os cabos (passam a gerados) e o detalhe sai com eles, sem a tarja."""
    from estructo.desenho import tarja_igualado as tj
    from estructo.protensao import editor as ped
    proj, ed, v, doc, ed_j = _abrir(janela, qtbot)
    v.cabos_gerados = False
    janela.confirmar_detalhar = lambda texto: True
    assert janela.refazer_detalhe_pelo_calculo(doc.id)
    sem = next(d for d in ed.documentos if d.id == doc.id)
    assert tj.sem_cabos(sem) and ped.info_do_documento(sem) is None
    assert sem.aplicacao["protensao"]["cabos_gerados"] is False
    assert any(o.ferro is not None for o in sem.objetos)                         # a passiva está lá
    texto = [o.anotacao.texto for o in sem.objetos if o.nivel == tj.N_TARJA_SEM_CABOS and o.anotacao is not None]
    assert texto == ["CABOS NÃO GERADOS"]
    assert janela.aplicar_protensao(ed, doc, {"tipo": "gerar_cabos", "preservar": True})
    com = next(d for d in ed.documentos if d.id == doc.id)
    assert v.cabos_gerados and not tj.sem_cabos(com) and ped.info_do_documento(com) is not None
