"""Painel «Vistas» da janela 3D (pedido do Eng. Rodrigo de 28/11/2026, como as vistas do Trimble Connect).

Oráculo: o que se salvou é o que volta. O teste monta um estado (câmera, corte, ocultar, transparência, cor, olho do
IFC, marcação), salva, muda tudo e aplica a vista: cada campo tem que ser igual ao montado.
"""
from __future__ import annotations

import base64

import pytest

from estructo.cena3d import CaixaCorte
from estructo.modelo.anotacoes import Anotacao, Marcacao


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista.desenhar_agora()
    j.autor_anotacao = "Rodrigo"
    return j


def _camera(j):
    c = j.vista.renderer.ren.GetActiveCamera()
    return tuple(c.GetPosition()), tuple(c.GetFocalPoint()), bool(c.GetParallelProjection())


def test_painel_vistas_no_trilho_com_barra_e_dicas(janela):
    janela.acoes_trilho["vistas"].trigger()
    assert janela.paineis.isVisible() and janela.paineis.currentWidget() is janela.vistas
    p = janela.vistas
    assert set(p.acoes) == {"salvar", "atualizar", "renomear", "subir", "descer", "excluir"}
    assert all(a.toolTip() and not a.icon().isNull() for a in p.acoes.values())
    assert p.vazio.isVisible() and p.lista.count() == 0
    assert p.acoes["salvar"].isEnabled() and not p.acoes["excluir"].isEnabled()
    assert janela.acoes_trilho["vistas"].isEnabled()


def test_salvar_mudar_e_voltar_a_vista(janela):
    v = janela.vista
    recebidas = []
    janela.vistasSalvasAlteradas.connect(recebidas.append)
    ids = sorted(v.cena.por_elemento)
    a, b, c = ids[:3]
    v.cena.ocultar([a])
    v.cena.definir_transparencia([b], True, 0.4)
    v.cena.definir_cor([c], (1.0, 0.0, 0.5))
    v.ajustar_caixa_corte((-1.0, -1.0, -1.0), (6.0, 6.0, 4.0))
    v.vista_padrao("topo")
    v.marcacoes().marcacoes = [Marcacao("Seta", [(0.0, 0.0, 0.0), (1.0, 1.0, 1.0)])]
    camera = _camera(janela)
    vs = janela.salvar_vista()
    assert vs.nome == "Vista 1" and vs.autor == "Rodrigo" and vs.data
    assert base64.b64decode(vs.miniatura)[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(recebidas) == 1 and recebidas[0][0].id == vs.id
    assert janela.vistas.lista.count() == 1 and not janela.vistas.vazio.isVisible()
    assert vs.marcacoes is not v.marcacoes().marcacoes            # cópia: a vista não segue a tela

    # muda tudo
    v.mostrar_tudo()
    v.cena.definir_transparencia([b], False)
    v.cena.definir_cor([c], None)
    v.definir_caixa_corte(False)
    v.vista_padrao("iso")
    v.limpar_marcacoes()
    assert v.cena.corte is None and _camera(janela) != camera

    janela.salvar_vista("Outra")
    assert janela.aplicar_vista(vs.id)
    assert janela.vistas.escolhido() == vs.id                     # a aplicada fica escolhida no painel
    cena = v.cena
    assert cena.ocultos == {a} and cena.transparentes == {b} and cena.opacidades == {b: 0.4}
    assert cena.cores == {c: (1.0, 0.0, 0.5)}
    assert cena.corte == CaixaCorte((-1.0, -1.0, -1.0), (6.0, 6.0, 4.0)) and v.caixa_corte.isChecked()
    pos, foco, orto = _camera(janela)
    assert pos == pytest.approx(camera[0]) and foco == pytest.approx(camera[1]) and orto == camera[2]
    assert v.ortogonal.isChecked() == camera[2]
    assert [m.tipo for m in v.marcacoes().marcacoes] == ["Seta"]


def test_plano_z_volta_concluido_no_mesmo_botao(janela):
    v = janela.vista
    v.planos["Z"].setChecked(True)                      # o botão Corte › Plano em Z
    plano = v.cena.corte
    assert plano is not None
    vs = janela.salvar_vista("Planta")
    v.planos["Z"].setChecked(False)
    assert v.cena.corte is None
    janela.aplicar_vista(vs.id)
    assert v.cena.corte == plano and v.planos["Z"].isChecked() and v.plano_concluido
    assert v.plano_ligado() == "Z"
    v.planos["Z"].setChecked(False)                     # desligar pelo botão tira o corte, como sempre
    assert v.cena.corte is None


def test_renomear_mover_atualizar_e_excluir(janela):
    v1 = janela.salvar_vista()
    v2 = janela.salvar_vista()
    assert [x.nome for x in janela.vistas_salvas] == ["Vista 1", "Vista 2"]
    assert not janela.renomear_vista(v2.id, "vista 1")             # nome repetido
    assert not janela.renomear_vista(v2.id, "  ")
    assert janela.renomear_vista(v2.id, "Fachada")
    janela.pedir_texto_ifc = lambda *_: "Corte AA"
    janela.pedir_renomear_vista(v1.id)
    assert [x.nome for x in janela.vistas_salvas] == ["Corte AA", "Fachada"]
    assert janela.mover_vista(v2.id, -1) and [x.nome for x in janela.vistas_salvas] == ["Fachada", "Corte AA"]
    assert not janela.mover_vista(v2.id, -1)
    lista = janela.vistas.lista
    assert lista.item(0).text().startswith("Fachada") and lista.currentItem().data(janela.vistas.ID) == v2.id
    assert not janela.vistas.acoes["subir"].isEnabled() and janela.vistas.acoes["descer"].isEnabled()

    janela.vista.cena.ocultar([sorted(janela.vista.cena.por_elemento)[0]])
    assert janela.atualizar_vista(v1.id)
    assert janela.vistas_salvas[1].estado["ocultos"] == [sorted(janela.vista.cena.por_elemento)[0]]

    janela.confirmar_ifc = lambda _p: False
    janela.pedir_excluir_vista(v1.id)
    assert len(janela.vistas_salvas) == 2
    janela.confirmar_ifc = lambda _p: True
    janela.pedir_excluir_vista(v1.id)
    assert [x.nome for x in janela.vistas_salvas] == ["Fachada"]


def test_vista_guarda_o_olho_dos_ifc(janela, tmp_path):
    from tests.test_ifc_disciplinas import IFC_PAREDE_MM
    caminho = tmp_path / "ARQ.ifc"
    caminho.write_text(IFC_PAREDE_MM, encoding="ascii")
    m = janela.carregar_ifc(str(caminho), "EST × ARQ")
    janela.estilo_ifc(m.id, visivel=False)
    vs = janela.salvar_vista()
    assert vs.estado["ifc_ocultos"] == [m.id]
    janela.estilo_ifc(m.id, visivel=True)
    assert janela.camada_ifc.atores[m.id][0].GetVisibility()
    janela.aplicar_vista(vs.id)
    assert not janela._modelo(m.id).visivel and not janela.camada_ifc.atores[m.id][0].GetVisibility()


def test_anotacao_capturada_guarda_o_estado_e_volta_a_ele(janela, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo.modelo import Obra, Projeto
    v = janela.vista
    v.ajustar_caixa_corte((-1.0, -1.0, -1.0), (6.0, 6.0, 4.0))
    oculto = sorted(v.cena.por_elemento)[0]
    v.cena.ocultar([oculto])
    janela.pedir_anotacao = lambda marc, cam: Anotacao("Furo", origem="Vista 3D", disciplina="EST × HID",
                                                       marcacoes=list(marc), camera=dict(cam))
    a = janela.capturar_anotacao()
    assert a.estado["corte"]["tipo"] == "caixa" and a.estado["ocultos"] == [oculto]

    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    e = janela.edificio
    e.anotacoes = [a]
    jp.projeto = Projeto(obra=Obra("X"), edificios=[e])
    j2 = jp.abrir_anotacao_no_3d(e, a.id)
    assert j2.vista.cena.corte == CaixaCorte((-1.0, -1.0, -1.0), (6.0, 6.0, 4.0))
    assert j2.vista.cena.ocultos == {oculto}
    j2.close()


def test_janela_principal_grava_as_vistas_com_desfazer(qtbot):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    jp.projeto = Projeto(obra=Obra("X", autores=["Rodrigo"]), edificios=[e])
    j = jp.abrir_vista3d_em_janela(e)
    vs = j.salvar_vista("Fachada")
    assert [x.nome for x in e.vistas_salvas] == ["Fachada"] and e.vistas_salvas[0].autor == "Rodrigo"
    j.renomear_vista(vs.id, "Fachada norte")
    assert e.vistas_salvas[0].nome == "Fachada norte"
    jp.pilha_configuracoes.undo()
    assert e.vistas_salvas[0].nome == "Fachada"
    j.close()
    j2 = jp.abrir_vista3d_em_janela(e)                             # outra vista abre com as vistas salvas
    assert [x.nome for x in j2.vistas_salvas] == ["Fachada"] and j2.vistas.lista.count() == 1
    j2.close()
