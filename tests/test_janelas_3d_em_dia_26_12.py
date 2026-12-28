"""Revisão do 3D linha a linha (26/12/2026): os painéis das janelas 3D acompanham o modelo.

Oráculo: os dados do próprio modelo depois do comando (nome, volume b × h × l à mão, bitola dada)."""
from __future__ import annotations

import os
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("vtkmodules")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from estructo.modelo import comandos as cm  # noqa: E402


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    j.historico = cm.Historico(projeto)
    qtbot.addWidget(j)
    j.show()
    j.vista.desenhar_agora()
    return j


def _comando(j, dif):
    j.historico.executar(dif)
    j.vista.aplicar(dif)


def _nomes(arvore) -> set[str]:
    saida, fila = set(), [arvore.invisibleRootItem()]
    while fila:
        item = fila.pop()
        saida.add(item.text(0))
        fila += [item.child(k) for k in range(item.childCount())]
    return saida


def _viga(j):
    return next(v for p in j.edificio.pavimentos for v in p.vigas)


def test_arvore_modelos_segue_o_modelo_com_os_niveis_abertos(janela, qtbot):
    viga = _viga(janela)
    raiz = janela.modelos.arvore.topLevelItem(0)
    raiz.child(0).setExpanded(True)
    aberto = raiz.child(0).text(0)
    _comando(janela, cm.alterar(janela.edificio, viga.id, nome="V987"))
    qtbot.waitUntil(lambda: "V987" in _nomes(janela.modelos.arvore), timeout=3000)
    raiz = janela.modelos.arvore.topLevelItem(0)
    assert next(raiz.child(k) for k in range(raiz.childCount()) if raiz.child(k).text(0) == aberto).isExpanded()
    _comando(janela, cm.apagar(janela.edificio, [viga.id], propagar=True))
    qtbot.waitUntil(lambda: "V987" not in _nomes(janela.modelos.arvore), timeout=3000)


def test_painel_fechado_so_se_refaz_ao_abrir(janela):
    acao = janela.acoes_trilho["modelos"]
    acao.trigger()
    assert not janela.paineis.isVisible()
    _comando(janela, cm.alterar(janela.edificio, _viga(janela).id, nome="V987"))
    janela.paineis_em_dia()
    assert "V987" not in _nomes(janela.modelos.arvore)
    acao.trigger()
    assert janela.paineis.isVisible() and "V987" in _nomes(janela.modelos.arvore)


def test_propriedades_do_elemento_escolhido_que_mudou(janela):
    viga = _viga(janela)
    janela.vista.selecionar({viga.id})
    janela.mostrar_propriedades(True)

    def volume():
        a = janela.propriedades.arvore
        return next(g.child(k).text(1) for g in (a.topLevelItem(i) for i in range(a.topLevelItemCount()))
                    for k in range(g.childCount()) if g.child(k).text(0) == "Volume")
    antes = volume()
    _comando(janela, cm.alterar(janela.edificio, viga.id, h=viga.h + 0.20))
    janela.paineis_em_dia()
    esperado = sum(p.volume for p in janela.vista.cena.prismas_de(viga.id))
    assert volume() != antes and volume() == f"{esperado:.3f} m³".replace(".", ",")


def test_ctrl_z_da_tag_traz_a_descricao_de_agora(janela, monkeypatch):
    from estructo.desenho import tag_inteligente as ti
    ed = janela.editor_bim
    t = ed.inserir_tag(("P1", (0.0, 0.0, 3.0), "P1"), 200, 200, texto="20/40")
    ed.tags = [replace(t, vinculo="elemento|x|")]
    ed.escolher(("tag", 0))
    ed.historico.append((list(ed.tags), []))            # o passo a desfazer guarda o texto de antes
    monkeypatch.setattr(ti, "texto_do_vinculo", lambda _e, _v: "20/60")
    ed.desfazer()
    assert ed.tags[0].texto == "20/60"


def _ferros(bitola):
    from estructo.colisao import barra3d as b3
    return [b3.Barra3D("A", ((0.05, 0.04, 0.04), (3.95, 0.04, 0.04)), bitola=bitola, elemento="V1")]


def _peca(nome):
    from estructo.colisao import hospedeiro as hp
    return hp.Prisma(nome, contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=4.0, eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))


def test_ferros_em_3d_mostram_a_barra_e_as_pecas_de_agora(qtbot):
    from PySide6.QtCore import Qt

    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    j = JanelaArmaduras3D(_ferros(10.0), [_peca("V1")], titulo="V1")
    qtbot.addWidget(j)
    j.selecionar_barras(["A"])
    assert "10" in j.propriedades.text() and "16" not in j.propriedades.text()
    j.opacas.item(0).setCheckState(Qt.CheckState.Checked)
    j.recarregar(_ferros(16.0), [_peca("V1"), _peca("P2")])
    assert "16" in j.propriedades.text()
    assert [j.opacas.item(k).text() for k in range(j.opacas.count())] == ["V1", "P2"]
    assert j.pecas_opacas() == {"V1"}


def test_render_novo_ainda_nao_foi_enviado(qtbot):
    from estructo_ui.vista3d.renderizar import DialogoRenderizar
    from estructo_ui.vista3d.widget import Vista3D
    v = Vista3D()
    qtbot.addWidget(v)
    d = DialogoRenderizar(v, [], v.renderer.ren.GetActiveCamera(), enviar=lambda *a, **k: "ok")
    qtbot.addWidget(d)
    um, dois = (np.full((90, 160, 3), c, np.uint8) for c in (50, 200))
    d._pronto(um)
    d.enviar_para_folha()
    assert d.b_folha.text() != "Enviar para a folha de perspectivas"
    d._pronto(dois)
    assert d.b_folha.text() == "Enviar para a folha de perspectivas"
    d._mostrar(um)                                       # a parcial do render que vai ser cancelado
    d._pronto(None)
    assert d.previa.pixmap().toImage().pixelColor(5, 5).red() == 200 and (d.imagem == 200).all()
    v.fechar()
