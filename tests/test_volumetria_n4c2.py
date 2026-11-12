"""N.4c2: inserir objeto paramétrico escolhido na biblioteca, por clique na planta e no 3D, com prévia.

Oráculos à mão (os mesmos do N.4a e do N.4b):
- Mesa padrão (volume 0,0455 m³: tampo 0,0384 e quatro pernas 0,0071) inserida em (10; 5) girada 90°
  ((x; y) → (10 − y; 5 + x)): pernas em (9,625; 4,425), (10,375; 4,425), (9,625; 5,575) e (10,375; 5,575).
- Guarda-corpo com n = 3 (s 1; H 1,1; d 0,04): 3 montantes π·0,02²·1,06 = 0,001272π e corrimão
  (2·1 + 0,04)·0,04·0,04 = 0,003264; soma 0,001272π + 0,003264 ≈ 0,0072601 m³, em 4 sólidos.
- No 3D, a mesa clicada na face 0,5 m acima do piso: o tampo fica com a base em 0,5 + (0,75 − 0,04) = 1,21 m.
"""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import Qt

from estructo.geometria import volumetria as gv
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm
from estructo_ui import volumetria_parametricos as vp
from tests.test_cortes_edicao import _janela
from tests.test_volumetria_n2b import _vista_com_cliques


@pytest.fixture(autouse=True)
def _sem_insercao():
    yield
    pm.definir_insercao(None)


def _mesa(angulo=math.pi / 2):
    return pm.Insercao(pm.para_json(bp.procurar(bp.exemplos(), "Mesa")), {}, angulo)


def test_mesa_pela_planta_com_previa_e_um_desfazer(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(vp, "perguntar_parametrico", lambda j: _mesa())
    janela.registro.executar("volumetria.parametrico")
    assert planta.comando == "vol_parametrico"
    planta.ponto_cursor = (10.0, 5.0)
    assert planta.previa_do_lancamento() == ("Volumetria:Paramétrico", ((10.0, 5.0),))
    from estructo.geometria.previa import solidos_da_previa
    previa = solidos_da_previa(ed, tipo.id, "Volumetria:Paramétrico", ((10.0, 5.0),), {})
    assert len({p.elemento_id for p in previa}) == 5 and all(p.id.startswith("previa:") for p in previa)
    planta._desenhar_previa()
    planta.ponto_escolhido((10.0, 5.0))
    assert len(tipo.volumetria) == 5 and len({o.grupo for o in tipo.volumetria}) == 1
    assert {o.objeto_parametrico for o in tipo.volumetria} == {"Mesa"}
    assert sum(gv.volume(o) for o in tipo.volumetria) == pytest.approx(0.0455, rel=1e-9)
    pernas = sorted((round(o.origem[0], 9), round(o.origem[1], 9)) for o in tipo.volumetria if o.altura > 0.5)   # pernas de 0,71
    assert pernas == [(9.625, 4.425), (9.625, 5.575), (10.375, 4.425), (10.375, 5.575)]
    janela.pilha_desfazer.undo()
    assert tipo.volumetria == []


def test_cancelar_a_janela_nao_inicia(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(vp, "perguntar_parametrico", lambda j: None)
    janela.registro.executar("volumetria.parametrico")
    assert planta.comando != "vol_parametrico" and pm.insercao_ativa() is None


def test_mesa_pelo_3d(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(vp, "perguntar_parametrico", lambda j: _mesa(0.0))
    janela.registro.executar("volumetria.parametrico")
    vista = _vista_com_cliques(monkeypatch, janela, tipo, tipo.cota + 0.5)
    assert vista.modo_volumetria == "Paramétrico"
    assert vista.previa_de_volumetria(1, 1)                       # a prévia aparece já no cursor
    vista.clicar(1, 1)
    assert len(tipo.volumetria) == 5
    tampo, = [o for o in tipo.volumetria if o.altura < 0.1]
    assert tampo.origem == pytest.approx((20.0, 2.0)) and tampo.cota_base == pytest.approx(1.21)
    assert planta.comando is None


def test_janela_valores_angulo_e_recusa(qtbot, tmp_path):
    dialogo = vp.JanelaParametricos(tmp_path / ("x" + bp.EXTENSAO))
    qtbot.addWidget(dialogo)
    assert dialogo.selecionar("Guarda-corpo")
    linha_n = next(r for r in range(dialogo.tabela.rowCount()) if dialogo.tabela.item(r, 0).text() == "n")
    dialogo.tabela.item(linha_n, 1).setText("3")
    objetos = dialogo._conferir()
    assert len(objetos) == 4
    assert sum(gv.volume(o) for o in objetos) == pytest.approx(0.001272 * math.pi + 0.003264, rel=1e-9)
    assert "4 sólidos" in dialogo.resumo.text() and dialogo.botao_inserir.isEnabled()
    dialogo.tabela.item(linha_n, 1).setText("1")                # abaixo do mínimo (2)
    assert not dialogo.botao_inserir.isEnabled() and "fora dos limites" in dialogo.resumo.text()
    dialogo.tabela.item(linha_n, 1).setText("abc")
    assert not dialogo.botao_inserir.isEnabled()
    dialogo.tabela.item(linha_n, 1).setText("2+1")                # expressão simples vale
    dialogo.angulo.setText("90")
    assert dialogo.inserir()
    assert dialogo.escolhido.valores["n"] == 3 and dialogo.escolhido.angulo == pytest.approx(math.pi / 2)
    assert dialogo.escolhido.definicao["nome"] == "Guarda-corpo"


def test_importar_grava_na_biblioteca_do_escritorio(qtbot, tmp_path):
    origem = tmp_path / ("origem" + bp.EXTENSAO)
    bib = bp.BibliotecaParametrica()
    bp.adicionar(bib, bp.procurar(bp.exemplos(), "Mesa"), "Escritório")
    bp.gravar(bib, origem)
    destino = tmp_path / "pasta" / vp.NOME_ARQUIVO
    dialogo = vp.JanelaParametricos(destino)
    qtbot.addWidget(dialogo)
    assert dialogo.importar(origem) == ["Mesa"]
    assert [i.definicao.nome for i in bp.abrir(destino).itens] == ["Mesa"]
    item = dialogo.arvore.currentItem()
    assert item.data(0, Qt.UserRole) == (vp.ORIGEM_ESCRITORIO, "Mesa")   # a importada fica escolhida


def test_biblioteca_do_escritorio_ruim_avisa_e_nao_e_apagada(qtbot, tmp_path):
    ruim = tmp_path / vp.NOME_ARQUIVO
    ruim.write_text("{", encoding="utf-8")
    dialogo = vp.JanelaParametricos(ruim)
    qtbot.addWidget(dialogo)
    assert "não abriu" in dialogo.aviso.text() and not dialogo.aviso.isHidden()
    assert not dialogo.botao_importar.isEnabled()
    assert dialogo.selecionar("Mesa")                                   # os exemplos continuam
    origem = tmp_path / ("origem" + bp.EXTENSAO)
    bp.gravar(bp.exemplos(), origem)
    assert dialogo.importar(origem) == []
    assert ruim.read_text(encoding="utf-8") == "{"                       # o arquivo do escritório fica intacto


def test_importar_arquivo_que_nao_existe_avisa(qtbot, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(vp.QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    destino = tmp_path / vp.NOME_ARQUIVO
    dialogo = vp.JanelaParametricos(destino)
    qtbot.addWidget(dialogo)
    assert dialogo.importar(tmp_path / "nada.json") == [] and "não existe" in avisos[0]
    assert not destino.exists()
