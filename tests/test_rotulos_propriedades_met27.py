"""MET.27: na vista de trabalho, ocultar os rótulos dos perfis e ver as propriedades da peça clicada no painel à direita (pedido do Eng. Rodrigo
de 25/12/2026)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QSettings
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401  (fixture)

from estructo.aplicacoes import lancar_pecas as lp
from estructo_ui.vista_trabalho import quadro as qd


@pytest.fixture
def principal(obra, qtbot, tmp_path):  # noqa: F811
    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e, _h, _v = obra
    _chapa(obra, (-0.11, 1.0), (0.11, 1.4), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(p)
    return j, j.projeto.edificios[0]


def _textos(vista, monkeypatch) -> list[str]:
    """Os rótulos de peça que o quadro da vez escreve ao pintar."""
    escritos = []
    if vista.em_3d:
        velho = type(vista.quadro_3d)._na_barra
        monkeypatch.setattr(type(vista.quadro_3d), "_na_barra", lambda self, p, x, *a: escritos.append(x.peca.nome) or velho(self, p, x, *a))
    else:
        velho = qd.QuadroVista._nome
        monkeypatch.setattr(qd.QuadroVista, "_nome", lambda self, p, x, cor: escritos.append(x.peca.nome) or velho(self, p, x, cor))
    vista.quadro.grab()
    monkeypatch.undo()
    return escritos


@pytest.mark.parametrize("em_3d", [False, True])
def test_rotulos_somem_tambem_o_da_escolhida(principal, monkeypatch, em_3d):
    j, e = principal
    vista = j.abrir_vista_de_trabalho()
    if em_3d:
        vista.abrir_3d()
    vista._peca_clicada(e.pilares[0].id, False)
    assert e.pilares[0].nome in _textos(vista, monkeypatch)
    vista.acao_rotulos.trigger()
    assert not _textos(vista, monkeypatch)
    vista.acao_rotulos.trigger()
    assert _textos(vista, monkeypatch)


def test_a_escolha_dos_rotulos_vale_na_proxima_vez(principal):
    j, _e = principal
    vista = j.abrir_vista_de_trabalho()
    assert vista.acao_rotulos.isChecked()
    vista.acao_rotulos.trigger()
    vista.close()
    outra = j.abrir_vista_de_trabalho()
    assert not outra.acao_rotulos.isChecked() and not outra.quadro_plano.mostrar_rotulos and not outra.quadro_3d.mostrar_rotulos


@pytest.mark.parametrize("em_3d", [False, True])
def test_clicar_na_peca_mostra_as_propriedades_dela(principal, qtbot, em_3d):
    j, e = principal
    vista = j.abrir_vista_de_trabalho()
    if em_3d:
        vista.abrir_3d()
    p = vista.propriedades
    vista.usar(qd.SELECIONAR)
    for x, tipo in ((e.pilares[0], "Pilar"), (e.chapas_metalicas[0], "Chapa metálica"), (e.pavimentos[-1].vigas[0], "Viga")):
        vista._peca_clicada(x.id, False)
        qtbot.waitUntil(lambda: p.titulo.text() == x.nome and p.descricao is not None, timeout=3000)
        assert p.descricao.tipo == tipo and not p.isHidden() and p.campos
    vista._peca_clicada("", False)
    qtbot.waitUntil(lambda: p.descricao is None, timeout=3000)
    assert p.isHidden() is em_3d                                    # no 3D o lugar é do painel de nós


def test_aplicar_no_painel_muda_a_peca_e_ctrl_z_volta(principal, qtbot):
    j, e = principal
    vista = j.abrir_vista_de_trabalho()
    vista.usar(qd.SELECIONAR)
    p, c = vista.propriedades, e.chapas_metalicas[0]
    vista._peca_clicada(c.id, False)
    qtbot.waitUntil(lambda: "espessura" in p.campos, timeout=3000)
    p.campos["espessura"].definir_valor(19.0)
    p.barra.aplicar.emit()
    assert e.chapas_metalicas[0].espessura == 19.0
    qtbot.waitUntil(lambda: p.campos["espessura"].valor() == 19.0, timeout=3000)
    j.desfazer_modelo()
    assert e.chapas_metalicas[0].espessura == 12.5
    qtbot.waitUntil(lambda: p.campos["espessura"].valor() == 12.5, timeout=3000)


def test_o_painel_da_vez_no_lado_direito(principal, qtbot):
    """Criando macro ou chapa, e no 3D com um nó escolhido, o lado direito é do painel dessa ferramenta."""
    from estructo.modelo import conjuntos_metalicos as cj
    j, e = principal
    vista = j.abrir_vista_de_trabalho()
    vista.usar(qd.CHAPA)
    assert vista.propriedades.isHidden()
    vista.usar(cj.TESOURA)
    assert vista.propriedades.isHidden()
    vista.usar(qd.SELECIONAR)
    assert not vista.propriedades.isHidden()
    vista.abrir_3d()
    vista._peca_clicada_3d(e.pilares[0].id, False)
    assert not vista.propriedades.isHidden()
    vista._nos_escolhidos([vista.quadro_3d.conteudo.nos[0].ponto], False)
    assert vista.propriedades.isHidden()


def test_janela_da_vista_fechada_nao_atrapalha_a_principal(principal, qtbot):
    j, e = principal
    vista = j.abrir_vista_de_trabalho()
    vista.close()
    qtbot.wait(50)
    j._selecionar_do_3d({e.pilares[0].id})
    assert j.inspector.titulo.text() == e.pilares[0].nome


def test_tipos_diferentes_juntos_e_o_conjunto_salvo_aqui_ficam_iguais_aos_do_modelador(principal, qtbot):
    """IU.TM1 com MET.27: a cópia mostra o comum aos tipos, aplica em todos num Ctrl+Z, e salva e copia para o painel do modelador."""
    j, e = principal
    vista = j.abrir_vista_de_trabalho()
    vista.usar(qd.SELECIONAR)
    p, pilar, viga = vista.propriedades, e.pilares[0], e.pavimentos[-1].vigas[0]
    vista._peca_clicada(pilar.id, False)
    vista._peca_clicada(viga.id, True)
    qtbot.waitUntil(lambda: len(p.partes) == 2, timeout=3000)
    assert p.titulo.text() == j.inspector.titulo.text() == "2 elementos" and list(p.campos) == list(j.inspector.campos)
    valores = p.valores_do_painel()
    p.salvar_conjunto("Da vista", valores or {"x": 1})
    assert [c.nome for c in j.inspector.conjuntos] == ["Da vista"]
    p.copiar_propriedades(avisar=False)
    assert j.inspector.copiado is p.copiado
