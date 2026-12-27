"""MET.30: o botão direito na peça metálica e o editor do desenho dela, na tela.

Oráculo: o desenho aberto é achado pela marca e pelo id da peça no modelo; as medidas, por contas à mão."""
from __future__ import annotations

import copy
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402

from estructo import detalhe_do_elemento as de  # noqa: E402
from estructo.aplicacoes import metalica_desenho as md  # noqa: E402
from estructo.desenho import cotas_metalica as cm  # noqa: E402
from estructo.desenho import ferramentas_metalica as fm  # noqa: E402

M = fm.PREFIXO


@pytest.fixture(scope="module")
def pronto():
    from tools.bench.capturar_met25 import montar
    p, e, _h, _v = montar()
    return NS(p=p, e=e, docs=md.documentos(e, p.criterios)[0])


@pytest.fixture
def principal(qtbot, monkeypatch, pronto):
    from estructo_ui.janela_principal import JanelaPrincipal
    p = copy.deepcopy(pronto.p)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    monkeypatch.setattr(j, "_edificio_de_trabalho", lambda: e)
    j.abertos = []
    monkeypatch.setattr(j, "abrir_detalhe", j.abertos.append)
    return NS(j=j, e=e, com_desenhos=lambda: e.documentos.extend(copy.deepcopy(pronto.docs)))


@pytest.fixture
def editor(qtbot, pronto):
    from estructo_ui.folha.editor_documento import janela_do_documento
    from estructo_ui.folha.editor_metalica import JanelaDesenhoMetalica

    def abrir(nome: str):
        w = janela_do_documento(copy.deepcopy(next(d for d in pronto.docs if d.nome == nome)))
        qtbot.addWidget(w)
        assert isinstance(w, JanelaDesenhoMetalica)
        w.resize(1500, 900)
        w.show()
        return w
    return abrir


def _acoes(menu) -> dict:
    return {a.objectName(): a for a in menu.actions() if a.objectName().startswith("editar")}


def _menu(j, ident: str) -> dict:
    j._selecionar_do_3d_agora({ident})                                   # o botão direito já escolhe a peça sob ele
    return _acoes(j.menu_da_planta(None, ident))


def _aberto(principal):
    return next(d for d in principal.e.documentos if d.id == principal.j.abertos[-1])


# --- o botão direito -----------------------------------------------------------------------------------------------------
def test_pilar_com_chapas_abre_o_conjunto_e_a_peca_simples(principal):
    j, e = principal.j, principal.e
    principal.com_desenhos()
    pilar, antes = e.pilares[0], len(e.documentos)
    a = _menu(j, pilar.id)
    assert [x.text() for x in a.values()] == ["Editar desenho do conjunto", "Editar desenho da peça simples"]
    a["editarConjunto"].trigger()
    conjunto = _aberto(principal)
    assert pilar.id in conjunto.aplicacao["elementos"] and not conjunto.aplicacao.get("peca_simples") and len(e.documentos) == antes
    a["editarPecaSimples"].trigger()                                     # criada na hora
    simples = _aberto(principal)
    assert simples.aplicacao["peca_simples"] and simples.nome == f"Perfil {conjunto.aplicacao['marca']}" and len(e.documentos) == antes + 1
    _menu(j, pilar.id)["editarPecaSimples"].trigger()
    assert _aberto(principal) is simples and len(e.documentos) == antes + 1       # a segunda vez abre a mesma
    j.desfazer_modelo()
    assert len(e.documentos) == antes


def test_viga_sem_solda_tem_um_desenho_so_e_chapa_abre_o_dela(principal):
    j, e = principal.j, principal.e
    principal.com_desenhos()
    sem_solda = next(d for d in e.documentos if d.nome == "VG1")
    sem_solda.aplicacao["pecas_no_desenho"] = []
    a = _menu(j, sem_solda.aplicacao["elementos"][0])
    assert [x.text() for x in a.values()] == ["Editar desenho da peça"]
    a["editarPecaSimples"].trigger()
    assert _aberto(principal) is sem_solda
    for c in e.chapas_metalicas:
        assert de.desenhos_da_peca(e, c)[1].nome.startswith("Chapa ")
        _menu(j, c.id)["editarPecaSimples"].trigger()
        assert c.id in _aberto(principal).aplicacao["elementos"] and _aberto(principal).nome.startswith("Chapa ")


def test_sem_detalhamento_gera_antes_de_abrir(principal):
    j, e = principal.j, principal.e
    assert not e.documentos
    assert j.abrir_desenho_da_peca(e.pilares[0].id, de.CONJUNTO)
    assert e.pilares[0].id in _aberto(principal).aplicacao["elementos"]


def test_botao_direito_na_vista_de_trabalho_e_no_3d_dela(principal, qtbot):
    from estructo.modelo import vistas_trabalho as vt
    j, e = principal.j, principal.e
    principal.com_desenhos()
    w = j.abrir_vista_de_trabalho()
    qtbot.addWidget(w)
    w.resize(1300, 800)
    w.abrir_vista(next(v for v in vt.prontas(e) if v.grupo == vt.ALINHAMENTO))
    pedidos = []
    w.menuPedido.disconnect()
    w.menuPedido.connect(lambda i, onde: pedidos.append(i))
    q = w.quadro
    q._ajustar = False
    peca = next(x for x in q.conteudo.pecas if x.peca.id == e.pilares[0].id and x.situacao != "fora")
    meio = ((peca.a[0] + peca.b[0]) / 2, (peca.a[1] + peca.b[1]) / 2)
    q._centro, q._escala = meio, 100.0
    p = q.na_tela(meio).toPoint()
    qtbot.mouseClick(q, Qt.MouseButton.RightButton, pos=p)
    assert len(pedidos) == 1 and j._elemento_armado(pedidos[0]) is not None
    qtbot.mouseClick(q, Qt.MouseButton.RightButton, pos=QPoint(5, 5))
    assert len(pedidos) == 1                                             # fora de qualquer peça
    w.abrir_3d()
    q3 = w.quadro_3d
    qtbot.waitUntil(lambda: q3.width() > 100)
    from estructo.aplicacoes import estrutura_3d as e3
    achado = next((x, y) for x in range(20, q3.width(), 12) for y in range(20, q3.height(), 12)
                  if e3.peca_na_tela(q3.conteudo, q3._camera(), (x, y), detalhes=q3._com_corpo) is not None)
    qtbot.mouseClick(q3, Qt.MouseButton.RightButton, pos=QPoint(*achado))
    assert len(pedidos) == 2 and pedidos[1]
    menu = j.menu_da_vista_de_trabalho(w, e.pilares[0].id)
    assert "editarConjunto" in _acoes(menu) and w.selecao == {e.pilares[0].id}


# --- o editor --------------------------------------------------------------------------------------------------------------
def test_faixa_so_com_ferramentas_da_metalica_e_lista_das_pecas(editor):
    w = editor("PL3")
    assert w.conferencia.count() == len({x["marca"] for x in w.vista.doc.aplicacao["pecas_no_desenho"]})
    assert w.botao_3d.isHidden()
    for nome in w.ferramentas_do_ribbon.values():
        from estructo.desenho import ferramentas_documento as fd
        assert nome in fd.FERRAMENTAS, nome


def test_cota_pela_tela_arrasta_grip_e_edita_o_texto(editor, monkeypatch):
    w = editor("PL3")
    v, n = w.vista, len(w.vista.doc.objetos)
    x0, y0, x1, y1 = next(c for c in v.doc.aplicacao["vistas"])["caixa"]
    assert w.usar(M + "Cota horizontal")
    v.clicar_ponto((x0, y0))
    v._mostrar_previa((x1, y0))
    v.clicar_ponto((x1, y0))
    v.concluir_ferramenta()                                              # Enter ou botão direito: agora o lugar da linha
    v._mostrar_previa(((x0 + x1) / 2, y0 - 0.05))
    assert v._itens_previa
    v.clicar_ponto(((x0 + x1) / 2, y0 - 0.05))
    novos = v.doc.objetos[n:]
    assert len(novos) == 1 and float(cm.medida(v.doc, novos[0].anotacao).replace(",", ".")) > 0
    assert novos[0].nivel == fm.N_COTA                                   # não no nível corrente
    v.ativar_selecionar()
    v.selecionar([novos[0].id])
    assert len(v.vertices_do_grip()[1]) == 3                             # dois pontos e a linha
    monkeypatch.setattr(w, "perguntar_cota", lambda *a: {"texto": "TÍPICO", "altura": 2.5})
    assert w.abrir_propriedades(novos[0].id)
    assert any(o.anotacao is not None and o.anotacao.texto == "TÍPICO" for o in v.doc.objetos)
    v.desfazer()
    v.desfazer()
    assert len(v.doc.objetos) == n


def test_solda_propriedades_e_gravacao(editor, monkeypatch):
    w = editor("PL3")
    v, n = w.vista, len(w.vista.doc.objetos)
    from estructo.desenho import simbolos_metalica as sm
    espec = sm.solda(sm.lado("Filete", tamanho="6"), contorno=True)
    monkeypatch.setattr(w, "perguntar_solda", lambda *a: (copy.deepcopy(espec), 2.0))
    assert w.usar(M + "Símbolo de solda")
    x0, y0, x1, y1 = v.doc.aplicacao["vistas"][0]["caixa"]
    v.clicar_ponto((x1, (y0 + y1) / 2))
    v.clicar_ponto((x1 + 0.08, (y0 + y1) / 2 + 0.05))
    novo = v.doc.objetos[-1]
    assert len(v.doc.objetos) == n + 1 and novo.anotacao.tipo == "Solda" and novo.nivel == fm.N_SOLDA
    v.selecionar([novo.id])
    assert [t for t, _f in v.acoes_de_contexto(novo.id)][:2] == ["Propriedades…", "Arrumar posição"]
    assert "objetos" in w.campos_alterados()


def test_vista_de_detalhe_grava_tambem_os_dados_do_desenho(editor, monkeypatch):
    w = editor("PL3")
    v = w.vista
    monkeypatch.setattr(w, "perguntar_numero", lambda *a: 2.0)
    assert w.usar(M + "Vista de detalhe")
    x0, y0, x1, y1 = v.doc.aplicacao["vistas"][0]["caixa"]
    antes = len(v.doc.aplicacao["vistas"])
    for p in ((x0, y0), (x0 + 0.1, y0 + 0.1), (x1 + 0.6, y0 - 0.3)):
        if v.ferramenta is not None:
            v.clicar_ponto(p)
    assert len(v.doc.aplicacao["vistas"]) == antes + 1
    assert {"objetos", "aplicacao"} <= set(w.campos_alterados())


def test_apagar_marca_acusa_na_lista_e_marcar_todas_repoe(editor):
    w = editor("PL3")
    w._selecionar_aviso(w.conferencia.item(0))
    marca = w.conferencia.item(0).data(Qt.ItemDataRole.UserRole)
    assert w.vista.selecionados
    w.apagar_selecao()
    assert w.titulo_conferencia.text().endswith("1 sem marca")
    assert w.acoes_proprias()["marcar_todas"]()
    assert w.titulo_conferencia.text().endswith("todas com marca")
    assert any(o.anotacao is not None and o.anotacao.tipo == "Marca" and marca in o.anotacao.texto for o in w.vista.doc.objetos)


def test_editor_do_concreto_nao_muda(qtbot):
    from estructo.desenho.documento import DocumentoDesenho
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.folha.editor_documento import janela_do_documento
    w = janela_do_documento(DocumentoDesenho(tipo="armadura_viga", nome="V1", aplicacao={"tipo": "viga"}))
    qtbot.addWidget(w)
    assert type(w) is JanelaDocumentoProjeto
    assert not any(t.startswith(M) for t in w.ferramentas_do_ribbon.values())


# --- vistas do modelo e refazer (MET.30b) -------------------------------------------------------------------------------------
@pytest.fixture
def editor_do_projeto(qtbot, pronto):
    from estructo_ui.folha.editor_documento import janela_do_documento

    def abrir(nome: str, edificio=None, **campos):
        doc = copy.deepcopy(next(d for d in pronto.docs if d.nome == nome))
        for c, v in campos.items():
            setattr(doc, c, v)
        w = janela_do_documento(doc, projeto=pronto.p, edificio=edificio or pronto.e)
        qtbot.addWidget(w)
        w.resize(1500, 900)
        w.show()
        return w
    return abrir


def test_criar_corte_e_vista_pelos_botoes(editor_do_projeto):
    from estructo_ui.folha.editor_metalica import CORTE, VISTA
    w = editor_do_projeto("VG1")
    perguntas = []
    w.perguntar_corte = lambda letra, antes: perguntas.append((letra, dict(antes))) or {"cotas": True, "ocultas": False, "ate": "distancia", "distancia": 50.0}
    w.perguntar_vista = lambda peca, antes: perguntas.append((peca.marca, dict(antes))) or {"olhar": "Ponta do fim", "escala": 20, "cotas": True, "ocultas": True}
    a = next(v["caixa"] for v in w.vista.doc.aplicacao["projecoes"] if v["nome"] == "alma")
    w.botoes[CORTE].click()
    assert w.vista.ferramenta.profundidade == 50.0 and perguntas[0] == ("B", {"escala": 5, "cotas": True, "ocultas": True})
    for q in ((a[0] + 0.1, a[1] - 0.02), (a[0] + 0.1, a[3] + 0.02), (a[0], a[1]), (2.0, -2.0)):
        w.vista._mostrar_previa(q)
        w.vista.clicar_ponto(q)
    w.botoes[VISTA].click()
    assert perguntas[1][0] == "VG1" and perguntas[1][1]["ocultas"] is False                       # a última escolha volta na janela seguinte
    w.vista.clicar_ponto((3.0, -2.0))
    assert [c["titulo"] for c in w.vista.doc.aplicacao["criadas"]] == ["CORTE B-B", "VISTA PONTA DO FIM"]
    campos = w.campos_alterados()
    assert len(campos["aplicacao"]["criadas"]) == 2 and campos["aplicacao"]["originais"] == []
    w.botoes[CORTE].click()                                                                         # MET.30d: a escala da vista (1:20) não passa ao corte
    for q in ((a[0] + 0.12, a[1] - 0.02), (a[0] + 0.12, a[3] + 0.02), (a[0], a[1]), (4.0, -2.0)):
        w.vista.clicar_ponto(q)
    assert [c["escala"] for c in w.vista.doc.aplicacao["criadas"]] == [5, 20, 5]
    w.vista.desfazer(), w.vista.desfazer(), w.vista.desfazer()
    assert not w.alterado()


def test_janela_da_vista_mostra_a_previa_e_sugere_a_escala(qtbot, editor_do_projeto):
    w = editor_do_projeto("VG1")
    j = w.janela_da_vista(w.peca_do_modelo(), {"escala": 5})
    qtbot.addWidget(j)
    assert j.valores() == {"olhar": "De cima", "escala": 5, "cotas": True, "ocultas": True} and j.amostra.tracos
    j.olhar.setCurrentIndex(j.olhar.findData("Isométrica SO"))
    assert j.valores()["escala"] == 20 and not j.cotas.isEnabled() and j.botao_ok.isEnabled()       # 5989,5 mm em até 300 mm de papel
    j.olhar.setCurrentIndex(0)
    assert j.valores()["escala"] == 5
    j.escala.setCurrentIndex(j.escala.findData(10))
    j.escala.activated.emit(j.escala.currentIndex())
    j.olhar.setCurrentIndex(j.olhar.findData("Isométrica SO"))
    assert j.valores()["escala"] == 10                                                              # a escolhida não muda sozinha


def test_janela_do_corte(qtbot):
    from estructo_ui.janelas.desenho_metalica import JanelaCorte
    j = JanelaCorte("C")
    qtbot.addWidget(j)
    assert j.windowTitle() == "Corte C-C" and "escala" not in j.valores() and not j.distancia.isEnabled()
    j.ate.setCurrentIndex(j.ate.findData("distancia"))
    j.distancia.setValue(80)
    assert j.distancia.isEnabled() and (j.valores()["ate"], j.valores()["distancia"]) == ("distancia", 80.0)


def test_refazer_do_modelo_na_janela(editor_do_projeto, pronto):
    outro = copy.deepcopy(pronto.e)
    for c in outro.chapas_metalicas[:3]:
        c.origem = (c.origem[0], c.origem[1], c.origem[2] + 0.3)
    for q in outro.parafusos_metalicos[:3]:
        q.lugares = [(float(x), float(y), float(z) + 0.3) for x, y, z in q.lugares]
    w = editor_do_projeto("PL3", outro, desatualizado=True, verificacao="Editada")
    assert "Refazer do modelo" in w.mensagem.text()
    assert w.peca_do_modelo() is None and "mudou no modelo" in w.mensagem.text()
    assert w.vista.iniciar_ferramenta(M + "Texto", texto="PINTAR")
    w.vista.clicar_ponto((0.0, -0.5))
    w.vista.ativar_selecionar()

    def textos():
        return [o.anotacao.texto for o in w.vista.doc.objetos if o.anotacao is not None]
    assert "1425" in textos()
    assert w.acoes_proprias()["refazer_modelo"]() and "o que foi editado à mão" in w.mensagem.text()
    assert {"1725", "PINTAR"} <= set(textos()) and "1425" not in textos() and not w.vista.selecionados
    assert w.campos_alterados()["desatualizado"] is False and w.peca_do_modelo() is not None
    w.vista.desfazer()
    assert "1425" in textos() and "PINTAR" in textos() and "desatualizado" not in w.campos_alterados()


def test_refazer_avisa_antes_do_que_nao_tem_lugar(editor_do_projeto, pronto):
    sem = copy.deepcopy(pronto.e)
    del sem.chapas_metalicas[:3], sem.parafusos_metalicos[:3]
    w, perguntas = editor_do_projeto("PL3", sem), []
    w.confirmar = lambda texto: bool(perguntas.append(texto))
    assert not w.refazer_do_modelo() and "CH1" in perguntas[0] and not w.alterado()
    w.confirmar = lambda texto: True
    assert w.refazer_do_modelo() and w.alterado()


def test_sem_projeto_ou_sem_mudanca_so_avisa(editor, editor_do_projeto):
    w = editor("PL3")
    assert not w.refazer_do_modelo() and "pelo projeto" in w.mensagem.text()
    assert not w.usar(M + "Criar corte") and w.botao_selecionar.isChecked()
    w = editor_do_projeto("Chapa CH1")
    assert not w.refazer_do_modelo() and w.mensagem.text().endswith("já está como no modelo") and not w.alterado()


def test_menu_da_direita_move_a_vista(editor):
    w = editor("VG1")
    pedidos = []
    w.vista.acaoPedida.connect(lambda acao, _i: pedidos.append(acao))
    from estructo.desenho import projecao_metalica as pj
    ident = pj.objetos_da_vista(w.vista.doc, "alma")[0]
    dict(w.vista.acoes_de_contexto(ident))["Mover vista"]()
    assert pedidos == ["Mover vista"] and w.vista.ferramenta.nome == M + "Mover vista"
