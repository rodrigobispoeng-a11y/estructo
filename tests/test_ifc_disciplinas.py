"""IFC das outras disciplinas na vista 3D da compatibilização (pedido do Eng. Rodrigo de 27/11/2026): cada IFC
independente, com estilo próprio, todos na mesma origem do edifício.

Oráculo da leitura: IFC4 escrito à mão no teste, uma parede IfcWall extrudada de um retângulo 2000 × 1000 mm
(centrado na origem do perfil) com 3000 mm de altura, posta em x = 10000 mm, num arquivo em MILÍMETROS. Em m, a caixa da
parede vai de (10 − 1, −0,5, 0) a (10 + 1, 0,5, 3): confere a conversão de unidade e o posicionamento em coordenadas de
mundo (mesma origem, sem deslocar)."""
import json

import pytest

IFC_PAREDE_MM = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [ReferenceView]'),'2;1');
FILE_NAME('arq','2026-11-28T00:00:00',(''),(''),'teste','teste','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCCARTESIANPOINT((0.,0.,0.));
#2=IFCDIRECTION((0.,0.,1.));
#3=IFCDIRECTION((1.,0.,0.));
#4=IFCAXIS2PLACEMENT3D(#1,#2,#3);
#5=IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,#4,$);
#6=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
#7=IFCUNITASSIGNMENT((#6));
#8=IFCPROJECT('0hSrX7Lu5BqfQq2V0Tq1aX',$,'P',$,$,$,$,(#5),#7);
#9=IFCCARTESIANPOINT((10000.,0.,0.));
#10=IFCAXIS2PLACEMENT3D(#9,$,$);
#11=IFCLOCALPLACEMENT($,#10);
#12=IFCCARTESIANPOINT((0.,0.));
#13=IFCAXIS2PLACEMENT2D(#12,$);
#14=IFCRECTANGLEPROFILEDEF(.AREA.,$,#13,2000.,1000.);
#15=IFCEXTRUDEDAREASOLID(#14,#4,#2,3000.);
#16=IFCSHAPEREPRESENTATION(#5,'Body','SweptSolid',(#15));
#17=IFCPRODUCTDEFINITIONSHAPE($,$,(#16));
#18=IFCWALL('1hSrX7Lu5BqfQq2V0Tq1aX',$,'Parede 1',$,$,#11,#17,$,$);
ENDSEC;
END-ISO-10303-21;
"""


@pytest.fixture
def ifc_arq(tmp_path):
    caminho = tmp_path / "Projeto-ARQ-R01.ifc"
    caminho.write_text(IFC_PAREDE_MM, encoding="ascii")
    return str(caminho)


def test_le_o_ifc_em_metros_na_mesma_origem(ifc_arq):
    from estructo.bim.leitura_ifc import limites, ler_ifc
    malhas = ler_ifc(ifc_arq)
    assert [(m.classe, m.nome) for m in malhas] == [("IfcWall", "Parede 1")]
    mn, mx = limites(malhas)
    assert tuple(mn) == pytest.approx((9.0, -0.5, 0.0)) and tuple(mx) == pytest.approx((11.0, 0.5, 3.0))
    assert len(malhas[0].triangulos) == 12                         # caixa: 6 faces × 2 triângulos
    assert ler_ifc(ifc_arq) is malhas                               # cache pelo arquivo


def test_arquivo_ruim_ou_ausente(tmp_path):
    from estructo.bim.leitura_ifc import ErroLeituraIFC, ler_ifc
    with pytest.raises(ErroLeituraIFC, match="não encontrado"):
        ler_ifc(str(tmp_path / "nada.ifc"))
    ruim = tmp_path / "ruim.ifc"
    ruim.write_text("isto não é IFC")
    with pytest.raises(ErroLeituraIFC, match="ilegível"):
        ler_ifc(str(ruim))


def test_modelo_ifc_estilo_padrao_validacao_e_arquivo(ifc_arq):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, validar
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    from estructo.modelo.modelos_ifc import COR_DISCIPLINA, novo_modelo, validar_modelo_ifc
    m = novo_modelo(ifc_arq, "EST × ARQ", "Arquitetura")
    assert m.cor == COR_DISCIPLINA["EST × ARQ"] and m.opacidade == 0.35 and m.visivel and m.arestas
    assert novo_modelo(ifc_arq, "EST × HID").opacidade == 1.0
    assert validar_modelo_ifc(m) == []
    for campo, valor, trecho in (("disciplina", "EST × XYZ", "disciplina"), ("cor", "azul", "cor"),
                                 ("opacidade", 1.5, "opacidade"), ("caminho", " ", "sem arquivo")):
        ruim = novo_modelo(ifc_arq, "EST × ARQ")
        setattr(ruim, campo, valor)
        assert any(trecho in e for e in validar_modelo_ifc(ruim)), campo
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")], modelos_ifc=[m])
    p = Projeto(obra=Obra("X"), edificios=[e])
    assert not [x for x in validar(p) if "modelos_ifc" in x.caminho]
    volta = de_dicionario(json.loads(json.dumps(para_dicionario(p))))
    assert volta.edificios[0].modelos_ifc == [m]


def test_disciplina_sugerida_pelo_nome_do_arquivo():
    from estructo_ui.vista3d.painel_ifc import disciplina_pelo_nome
    assert disciplina_pelo_nome("OBRA-ARQ-R03.ifc") == "EST × ARQ"
    assert disciplina_pelo_nome("obra_hid_agua_fria.ifc") == "EST × HID"
    assert disciplina_pelo_nome("Obra SAN esgoto.ifc") == "EST × SAN"
    assert disciplina_pelo_nome("OBRA-ELE.ifc") == "EST × ELE"
    assert disciplina_pelo_nome("modelo.ifc") == "EST × ARQ"            # sem pista: a arquitetura
    assert disciplina_pelo_nome("CHARQUEADA.ifc") == "EST × ARQ"         # «ARQ» só como palavra


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import Edificio, Pavimento
    from estructo_ui.vista3d.janela import JanelaVista3D
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    j = JanelaVista3D(e)
    qtbot.addWidget(j)
    j.resize(800, 600)
    j.show()
    qtbot.waitExposed(j)
    return j


def test_carregar_estilo_olho_e_remover_na_janela_3d(janela, ifc_arq, tmp_path, qtbot):
    from estructo.bim.leitura_ifc import ler_ifc
    emitidos = []
    janela.modelosIfcAlterados.connect(emitidos.append)
    janela.escolher_arquivo_ifc = lambda: ifc_arq
    janela.escolher_disciplina_ifc = lambda caminho: "EST × ARQ"
    m = janela.pedir_ifc()
    assert m is not None and m.nome == "Projeto-ARQ-R01" and m.disciplina == "EST × ARQ"
    assert emitidos and emitidos[-1] == [m]
    faces, arestas = janela.camada_ifc.atores[m.id]
    assert janela.vista.renderer.ren.HasViewProp(faces) and not faces.GetPickable()
    assert faces.GetProperty().GetOpacity() == pytest.approx(0.35)
    assert faces.GetProperty().GetColor() == pytest.approx((0xD9 / 255, 0xCB / 255, 0xB0 / 255))
    # mesma origem: a caixa do ator é a do IFC em m
    assert faces.GetBounds() == pytest.approx((9.0, 11.0, -0.5, 0.5, 0.0, 3.0))
    assert [i.data(0, janela.modelos.ID_IFC) for i in janela.modelos.itens_ifc()] == [m.id]
    assert janela.modelos.itens_ifc()[0].text(0) == "EST × ARQ  ·  Projeto-ARQ-R01"     # disciplina primeiro
    # segundo IFC, independente, outra disciplina e outro estilo
    hid = tmp_path / "Projeto-HID.ifc"
    hid.write_text(IFC_PAREDE_MM, encoding="ascii")
    m2 = janela.carregar_ifc(str(hid), "EST × HID")
    janela.estilo_ifc(m2.id, cor="#00FF00", opacidade=0.5, arestas=False)
    f2, a2 = janela.camada_ifc.atores[m2.id]
    assert f2.GetProperty().GetColor() == pytest.approx((0.0, 1.0, 0.0)) and not a2.GetVisibility()
    assert janela.camada_ifc.atores[m.id][0].GetProperty().GetOpacity() == pytest.approx(0.35)   # o 1º não muda
    # olho do painel oculta só aquele IFC
    item = janela.modelos.itens_ifc()[0]
    janela.modelos._clicado(item, janela.modelos.COL_OLHO)
    assert not janela.modelos_ifc[0].visivel and not janela.camada_ifc.atores[m.id][0].GetVisibility()
    assert janela.camada_ifc.atores[m2.id][0].GetVisibility()
    # cores do próprio IFC: escalares por vértice
    janela.estilo_ifc(m2.id, cor="")
    assert janela.camada_ifc.atores[m2.id][0].GetMapper().GetScalarVisibility()
    # corte da vista vale também para os IFC
    from estructo.cena3d import CaixaCorte
    janela.vista.renderer.definir_corte(CaixaCorte((9.5, -1.0, 0.0), (12.0, 1.0, 2.0)))
    janela.vista.desenhar_agora()
    assert janela.camada_ifc.atores[m.id][0].GetMapper().GetClippingPlanes().GetNumberOfItems() == 6
    # controle de visualização na barra do alto (pedido de 27/11/2026): um item por IFC, mostrar/ocultar todos
    janela._montar_menu_ifc()
    acoes = {a.objectName(): a for a in janela.menu_ifc.actions()}
    assert not acoes[f"tc_ifc_{m.id}"].isChecked() and acoes[f"tc_ifc_{m2.id}"].isChecked()
    assert acoes[f"tc_ifc_{m2.id}"].text().startswith("EST × HID  ·  ")
    acoes[f"tc_ifc_{m.id}"].setChecked(True)
    assert janela.modelos_ifc[0].visivel and janela.camada_ifc.atores[m.id][0].GetVisibility()
    acoes["tc_ifc_ocultar_todos"].trigger()
    assert not any(x.visivel for x in janela.modelos_ifc)
    janela.botoes["ifc_disciplinas"].click()                             # clique: nenhum visível → mostra todos
    assert all(x.visivel for x in janela.modelos_ifc)
    janela.botoes["ifc_disciplinas"].click()
    assert not any(x.visivel for x in janela.modelos_ifc)
    janela.mostrar_ifc(None, True)
    # painel Modelos: a linha da estrutura não se renomeia nem se exclui; a do IFC sim
    pm = janela.modelos
    pm.arvore.setCurrentItem(pm.arvore.topLevelItem(0))
    assert not pm.acoes_modelo["excluir"].isEnabled() and not pm.acoes_modelo["renomear"].isEnabled()
    assert pm.acoes_modelo["adicionar"].isEnabled() and pm.acoes_modelo["enquadrar"].isEnabled()
    pm.arvore.setCurrentItem(pm.itens_ifc()[1])
    assert pm.acoes_modelo["excluir"].isEnabled()
    janela.pedir_texto_ifc = lambda titulo, rotulo, texto: "Hidráulica R02"
    pm.acoes_modelo["renomear"].trigger()
    assert janela.modelos_ifc[1].nome == "Hidráulica R02"
    # substituir pelo arquivo da revisão nova: mantém nome, disciplina e estilo
    rev = tmp_path / "Projeto-HID-R03.ifc"
    rev.write_text(IFC_PAREDE_MM.replace("10000.,0.,0.", "20000.,0.,0."), encoding="ascii")
    estilo = (janela.modelos_ifc[1].nome, janela.modelos_ifc[1].opacidade)
    assert janela.substituir_ifc(m2.id, str(rev))
    assert janela.modelos_ifc[1].caminho == str(rev) and (janela.modelos_ifc[1].nome, janela.modelos_ifc[1].opacidade) == estilo
    assert janela.camada_ifc.atores[m2.id][0].GetBounds()[:2] == pytest.approx((19.0, 21.0))
    assert not janela.substituir_ifc(m2.id, str(tmp_path / "nao.ifc"))
    janela.enquadrar_modelo(m2.id)
    assert janela.vista.renderer.ren.GetActiveCamera().GetFocalPoint() == pytest.approx((20.0, 0.0, 1.5))
    # excluir pede confirmação
    janela.confirmar_ifc = lambda pergunta: False
    janela.pedir_excluir_ifc(m.id)
    assert len(janela.modelos_ifc) == 2
    janela.confirmar_ifc = lambda pergunta: True
    janela.pedir_excluir_ifc(m.id)
    assert [x.id for x in janela.modelos_ifc] == [m2.id] and m.id not in janela.camada_ifc.atores
    assert pm.arvore.topLevelItem(0).data(0, pm.ID_IFC) is None                # a estrutura continua
    assert len(ler_ifc(ifc_arq)) == 1


def test_ifc_que_nao_abre_fica_na_lista_em_vermelho(janela, tmp_path):
    from estructo.modelo.modelos_ifc import novo_modelo
    janela.definir_modelos_ifc([novo_modelo(str(tmp_path / "sumiu.ifc"), "EST × ELE", "Elétrica")])
    mid = janela.modelos_ifc[0].id
    assert "não encontrado" in janela.erros_ifc[mid] and mid not in janela.camada_ifc.atores
    assert janela.carregar_ifc(str(tmp_path / "outro.ifc"), "EST × ELE") is None


def test_janela_principal_grava_os_ifc_e_reabre_juntos(qtbot, ifc_arq):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    jp.projeto = Projeto(obra=Obra("X"), edificios=[e])
    j = jp.abrir_3d_compatibilizacao(e)
    assert j.paineis.isVisible() and j.paineis.currentWidget() is j.modelos
    m = j.carregar_ifc(ifc_arq, "EST × ARQ")
    assert e.modelos_ifc == [m]                                   # foi para o projeto
    j.estilo_ifc(m.id, opacidade=0.8)
    assert e.modelos_ifc[0].opacidade == 0.8
    j.close()
    j2 = jp.abrir_vista3d_em_janela(e)                             # outra vista abre com o IFC
    assert list(j2.camada_ifc.atores) == [m.id]
    j2.close()


def test_clique_no_elemento_do_ifc_seleciona_e_mostra_propriedades(janela, ifc_arq):
    m = janela.carregar_ifc(ifc_arq, "EST × ARQ")
    janela.estilo_ifc(m.id, opacidade=1.0)
    janela.enquadrar_modelo(m.id)
    janela.vista.desenhar_agora()
    x, y = janela.vista.renderer.ponto_na_tela((10.0, 0.0, 1.5))       # meio da parede
    janela.vista.clicar(int(round(x)), int(round(y)))
    assert janela.selecao_ifc is not None and janela.selecao_ifc[:2] == (m.id, 0)
    assert janela.barra_selecao.isVisible() and janela.barra_selecao.contagem.text() == "1 selecionado(s)"
    assert len(janela.camada_ifc._atores_destaque) == 2                  # face areia + contorno ouro
    # «informação» da barra flutuante abre as Propriedades do elemento do IFC
    janela.barra_selecao.botoes["propriedades"].click()
    assert janela.propriedades.isVisible()
    grupos = dict(janela.grupos_ifc())
    assert dict(grupos["Elemento"])["Nome"] == "Parede 1" and dict(grupos["Elemento"])["Classe IFC"] == "IfcWall"
    assert dict(grupos["Elemento"])["GlobalId"] == "1hSrX7Lu5BqfQq2V0Tq1aX"
    assert dict(grupos["Geometria"])["Dimensões (x × y × z)"] == "2 × 1 × 3 m"     # oráculo: 2000 × 1000 × 3000 mm
    assert dict(grupos["Modelo"])["Disciplina"] == "EST × ARQ"
    arvore = janela.propriedades.arvore
    assert [arvore.topLevelItem(k).text(0) for k in range(arvore.topLevelItemCount())][0] == "Elemento"
    # clique no vazio limpa
    janela.vista.clicar(2, 2)
    assert janela.selecao_ifc is None and janela.camada_ifc._atores_destaque == []
    # escolher a estrutura tira a escolha do IFC
    janela.vista.clicar(int(round(x)), int(round(y)))
    janela._selecao_mudou(frozenset({"P1"}))
    assert janela.selecao_ifc is None


def test_ifc_lido_fora_da_linha_da_tela(janela, ifc_arq, monkeypatch):
    """Fluidez (11/12/2026): o IFC grande levava até 35 s na linha da tela; a leitura vai para uma linha de cálculo e o
    resultado na tela é o mesmo."""
    import threading

    from estructo.bim import leitura_ifc
    linhas = []
    original = leitura_ifc.ler_ifc
    monkeypatch.setattr(leitura_ifc, "ler_ifc",
                        lambda *a, **k: (linhas.append(threading.current_thread()), original(*a, **k))[1])
    m = janela.carregar_ifc(str(ifc_arq), "EST × ARQ")
    assert m is not None and m.id in janela.camada_ifc.atores
    assert linhas and all(t is not threading.main_thread() for t in linhas)
