"""N.7b: treliça por dois pontos (pedido de 24/12/2026): os apoios primeiro, na planta ou no 3D, e depois a janela.

Oráculos à mão: apoios em (10; 5) e (16; 13): vão √(6² + 8²) = 10 m e direção atan2(8; 6) = 53,1301°; o topo do último
nó fica no segundo ponto. No 3D, os cliques em (20; 2) e (22; 5) dão o vão √(2² + 3²) = √13."""
from __future__ import annotations

import math

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm
from estructo.modelo import volumetria as vol
from estructo_ui import volumetria_parametricos as vp
from tests.test_cortes_edicao import _janela
from tests.test_volumetria_n2b import _vista_com_cliques


@pytest.fixture(autouse=True)
def _esquecer():
    pm.lembrar_trelica(None)
    yield
    pm.lembrar_trelica(None)


def _na_janela(monkeypatch, tmp_path, agir):
    """Troca o exec da janela por `agir(dialogo)`; devolve a lista das janelas abertas."""
    abertas = []

    def executar(dialogo):
        abertas.append(dialogo)
        agir(dialogo)
        return 0
    monkeypatch.setattr(vp.JanelaParametricos, "exec", executar)
    monkeypatch.setattr(vp, "caminho_da_biblioteca", lambda _p: tmp_path / vp.NOME_ARQUIVO)
    return abertas


def _mudar(dialogo, **valores):
    for r in range(dialogo.tabela.rowCount()):
        nome = dialogo.tabela.item(r, 0).text()
        if nome in valores:
            dialogo.tabela.item(r, 1).setText(valores[nome])


def _pontas(objetos):
    """Pontos do eixo do banzo inferior nas pontas, em planta (a peça se estende meia alma além de cada apoio)."""
    o = next(x for x in objetos if x.atributos["Peça"] == "Banzo inferior")
    us = [u for u, _ in o.secao]
    return [(o.origem[0] + u * math.cos(o.angulo), o.origem[1] + u * math.sin(o.angulo)) for u in (min(us), max(us))]


def test_na_planta_os_pontos_vem_antes_da_janela(qtbot, monkeypatch, tmp_path):
    janela, planta, ed, tipo = _janela(qtbot)

    def agir(d):
        assert d.selecionar("Treliça Howe, duas águas")
        _mudar(d, montantes="5", altura_final="2,5")
        assert d.inserir()
    abertas = _na_janela(monkeypatch, tmp_path, agir)
    janela.registro.executar("volumetria.trelica")
    assert planta.comando == "vol_trelica" and not abertas
    planta.ponto_escolhido((10.0, 5.0))
    assert not abertas and tipo.volumetria == []
    planta.ponto_cursor = (16.0, 13.0)
    assert planta.previa_do_lancamento() == ("Volumetria:Treliça", ((10.0, 5.0), (16.0, 13.0)))
    planta._desenhar_previa()
    r = planta.previa.path().boundingRect()
    assert (r.width(), r.height()) == pytest.approx((6.0, 8.0), abs=0.2)
    planta.ponto_escolhido((16.0, 13.0))
    d, = abertas
    vao = next(r for r in range(d.tabela.rowCount()) if d.tabela.item(r, 0).text() == "vao")
    assert d.tabela.item(vao, 1).text() == "10" and d.angulo.text() == "53,1301" and d.angulo.isReadOnly()
    assert {o.objeto_parametrico for o in tipo.volumetria} == {"Treliça Howe, duas águas"}
    assert [o.atributos["Peça"] for o in tipo.volumetria].count("Montante") == 5
    a, b = _pontas(tipo.volumetria)
    assert a == pytest.approx((10.0, 5.0), abs=1e-9) and b == pytest.approx((16.0, 13.0), abs=1e-9)
    janela.pilha_desfazer.undo()
    assert tipo.volumetria == []


def test_a_janela_repete_a_ultima_trelica(qtbot, monkeypatch, tmp_path):
    janela, planta, ed, tipo = _janela(qtbot)
    vistos = []

    def agir(d):
        if not vistos:
            d.selecionar("Treliça Fink")
            _mudar(d, altura_final="3")
            d.altura_base.setText("4")
        vistos.append((d.definicao_atual().nome, d.valores()["altura_final"], d.valores()["vao"], d.altura_base.text()))
        d.inserir()
    _na_janela(monkeypatch, tmp_path, agir)
    for y, comprimento in ((0.0, 12.0), (6.0, 14.0)):
        janela.registro.executar("volumetria.trelica")
        planta.ponto_escolhido((0.0, y))
        planta.ponto_escolhido((comprimento, y))
    assert vistos == [("Treliça Fink", 3.0, 12.0, "4"), ("Treliça Fink", 3.0, 14.0, "4")]
    assert {o.cota_base for o in tipo.volumetria} == {4.0} and len({o.grupo for o in tipo.volumetria}) == 2


def test_cancelar_e_pontos_iguais_nao_inserem(qtbot, monkeypatch, tmp_path):
    janela, planta, ed, tipo = _janela(qtbot)
    abertas = _na_janela(monkeypatch, tmp_path, lambda d: d.reject())
    janela.registro.executar("volumetria.trelica")
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((10.0, 0.0))
    assert len(abertas) == 1 and tipo.volumetria == []
    from estructo_ui import volumetria as vu
    assert vu.trelica_por_pontos(janela, ed, tipo.id, (1.0, 1.0), (1.0, 1.0)) is None and len(abertas) == 1


def test_no_3d_a_base_fica_na_cota_do_clique(qtbot, monkeypatch, tmp_path):
    janela, planta, ed, tipo = _janela(qtbot)

    def agir(d):
        assert d.valores()["vao"] == pytest.approx(math.sqrt(13))
        _mudar(d, montantes="3")
        assert d.inserir()
    abertas = _na_janela(monkeypatch, tmp_path, agir)
    janela.registro.executar("volumetria.trelica")
    vista = _vista_com_cliques(monkeypatch, janela, tipo, tipo.cota + 0.5)
    vista.clicar(1, 1)
    assert not abertas and vista.previa_de_volumetria(2, 2)
    vista.clicar(2, 2)
    assert len(abertas) == 1 and planta.comando is None
    assert min(gv.cotas(o)[0] for o in tipo.volumetria) == pytest.approx(0.5)
    assert all(o.origem == pytest.approx((20.0, 2.0)) for o in tipo.volumetria)
    assert tipo.volumetria[0].angulo == pytest.approx(math.atan2(3, 2))


def test_a_lista_so_tem_trelicas(qtbot, tmp_path):
    d = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO, pontos=((0.0, 0.0), (8.0, 0.0)))
    qtbot.addWidget(d)
    nomes = {i.data(0, 256)[1] for i in d._itens()}
    assert nomes == {x.nome for x in bp.da_categoria(bp.exemplos(), bp.CATEGORIA_TRELICAS)}
    assert d.botao_inserir.isEnabled()
    livre = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO)
    qtbot.addWidget(livre)
    assert livre.selecionar("Mesa") and not livre.angulo.isReadOnly()


def test_vao_que_nao_monta_fica_sem_previa():
    assert vol.objetos_dos_pontos(vol.TRELICA, [(0.0, 0.0), (0.2, 0.0)]) == []
    assert len(vol.objetos_dos_pontos(vol.TRELICA, [(0.0, 0.0), (15.0, 0.0)])) == 19


def test_botao_no_ribbon():
    from estructo_ui.ribbon import ETAPAS
    assert "volumetria.trelica" in [i.id for e in ETAPAS for a in e.abas for g in a.grupos for i in g.itens]
