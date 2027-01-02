"""MET.30d: a moldura e as propriedades de cada vista do desenho da peça metálica, sem tela e na tela.

Oráculos à mão, do galpão de exemplo: a VM.1 sai em 1:5; o corte A dela mostra a chapa de topo de 165 × 340 mm. Em 1:2, o desenho em metros do
modelo na escala 1:5 mede 5/2 = 2,5 vezes: 412,5 × 850 mm, com as cotas nas mesmas distâncias de papel e os mesmos números."""
from __future__ import annotations

import copy

import pytest
from test_editor_metalica_met30b import (  # noqa: F401
    Sessao,
    _corte_da_viga,
    _refeito,
    _textos,
    editada,
    folhas,
    galpao,
    outro_modelo,
    pecas,
)

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes import metalica_propriedades as mp
from estructo.aplicacoes import metalica_refazer as mr
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import projecao_metalica as pj


def _lados(v) -> list[float]:
    return [v["caixa"][2] - v["caixa"][0], v["caixa"][3] - v["caixa"][1]]


def _da(s, nome: str) -> list:
    ids = set(pj.da_vista(s.doc, nome))
    return [o for o in s.doc.objetos if o.id in ids]


def _refazer(s, galpao):  # noqa: F811
    p, e = galpao

    def f(novo, trocas, interrupcao=None, antes=()):
        return mr.refazer(e, p.criterios, novo, mr.base_do_desenho(s.original, [*s.acoes, *antes]), trocas, interrupcao)
    return f


def _criada(s) -> str:
    return pj.CRIADA + s.doc.aplicacao["criadas"][-1]["id"]


# --- a moldura --------------------------------------------------------------------------------------------------------------
def test_moldura_de_cada_vista_contem_o_que_e_dela(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    caixas = mp.molduras(s.doc)
    assert set(caixas) == {"mesa 0", "alma", "corte A"}
    for nome, c in caixas.items():
        v = s.vista(nome)["caixa"]
        assert c[0] < v[0] and c[1] < v[1] and c[2] > v[2] and c[3] > v[3]
        assert mp.vista_no_ponto(caixas, ((v[0] + v[2]) / 2, (v[1] + v[3]) / 2)) == nome
    assert mp.vista_no_ponto(caixas, (9.0, 9.0)) == ""


# --- a escala da vista gerada pela folha --------------------------------------------------------------------------------------
def test_corte_da_folha_em_outra_escala(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    antes = {o.id: o for o in s.doc.objetos}
    s.fazer(mp.alterar(s.doc, "corte A", escala=2))
    v = s.vista("corte A")
    assert _lados(v) == pytest.approx([0.4125, 0.850], abs=1e-3) and v["k"] == 2.5
    assert "ESCALA 1:2" in _textos(_da(s, "corte A"))
    for nome in ("mesa 0", "alma"):                          # as outras não mudam
        assert all(antes[o.id] == o for o in _da(s, nome))
    linhas = {}                                              # as linhas de cota ficam à mesma distância de papel do contorno
    for doc, quem in ((s.original, 0), (s.doc, 1)):
        caixa = next(x for x in pj.projecoes(doc) if x["nome"] == "corte A")["caixa"]
        for g in {o.conjunto for o in doc.objetos if o.id in set(pj.da_vista(doc, "corte A")) and o.conjunto.startswith(cm.COTA)}:
            c = cm.corrente_de(doc, next(o.id for o in doc.objetos if o.conjunto == g))
            k = 1 if abs(c.direcao[0]) > 0.5 else 0
            linhas.setdefault(g, []).append((min((c.posicao[k] - caixa[k], c.posicao[k] - caixa[k + 2]), key=abs), [t.texto or cm.medida(doc, t) for t in
                                             (o.anotacao for o in doc.objetos if o.conjunto == g and o.anotacao is not None)]))
    assert linhas and all(a[0] == pytest.approx(b[0], abs=1e-6) and a[1] == b[1] for a, b in linhas.values())
    traco = [o for o in antes.values() if o.nivel == 221 and o.primitiva is not None and all(abs(a - b) > 1e-9 for a, b in zip(*o.primitiva.pontos[:2]))]
    atuais = {o.id: o for o in s.doc.objetos}
    for o in traco:                                          # o traço da ponta não cresce
        (a, b), (c, d) = o.primitiva.pontos, atuais[o.id].primitiva.pontos
        assert (b[0] - a[0], b[1] - a[1]) == pytest.approx((d[0] - c[0], d[1] - c[1]), abs=1e-9)


def test_vista_que_cresce_nao_passa_por_cima_das_outras(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.fazer(mp.alterar(s.doc, "alma", escala=2))
    caixas = mp.molduras(s.doc)
    assert not any(mp._cruzam(caixas["alma"], c) for n, c in caixas.items() if n != "alma")


def test_cota_nova_mede_a_peca_na_vista_ampliada(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.fazer(mp.alterar(s.doc, "corte A", escala=2))
    x0, y0, x1, _y1 = s.vista("corte A")["caixa"]
    cota = s.usar("Cota horizontal", (x0, y0), (x1, y0), None, (x0, y0 - 0.1))
    assert [cm.texto_da_cota(s.doc, o.anotacao) for o in cota] == ["165"]
    s.fazer(mp.alterar(s.doc, "corte A", escala=10))         # a feita à mão acompanha
    assert _lados(s.vista("corte A")) == pytest.approx([0.0825, 0.170], abs=1e-3)
    assert [cm.texto_da_cota(s.doc, o.anotacao) for o in s.doc.objetos if o.id == cota[0].id] == ["165"]


def test_so_o_texto_trocado_conta_como_edicao(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.fazer(mp.alterar(s.doc, "corte A", escala=2))
    assert mr.originais(s.original, s.doc, s.acoes) == []
    s.fazer(mp.alterar(s.doc, "corte A", titulo="CORTE NA CHAPA"))
    assert [x["anotacao"]["texto"] for x in mr.originais(s.original, s.doc, s.acoes)] == ["CORTE A-A"]


@pytest.mark.parametrize("nome", ["VM.1", "PM.3"])
def test_refazer_mantem_a_escala_e_o_titulo(galpao, folhas, nome):  # noqa: F811
    p, e = galpao
    s = Sessao(folhas[nome])
    for v in [v["nome"] for v in pj.projecoes(s.doc)]:
        s.fazer(mp.alterar(s.doc, v, titulo=f"VISTA {v}", escala=4))
    doc = s.gravado()
    r, novo = _refeito(e, p.criterios, doc)
    assert r.igual and not r.avisos
    assert mr.mesmo_desenho(novo, doc)
    s.doc, s.original, s.acoes = copy.deepcopy(novo), novo, []                                      # gravado e aberto de novo
    s.fazer(ms.com_a_edicao(s.doc, 20))                                                             # o desenho inteiro em outra escala
    n = int(folhas[nome].escala)
    assert all(mp.ler(s.doc, v["nome"]).escala == pytest.approx(4 * 20 / n) for v in pj.projecoes(s.doc))
    assert all(t == f"ESCALA 1:{cm.escrever(4 * 20 / n)}" for t in _textos(s.doc.objetos) if t.startswith("ESCALA 1:"))
    r, novo = _refeito(e, p.criterios, s.gravado())
    assert not r.avisos and sorted(_textos(novo.objetos)) == sorted(_textos(s.doc.objetos))
    assert [_lados(v) for v in pj.projecoes(novo)] == [pytest.approx(_lados(v), abs=1e-6) for v in pj.projecoes(s.doc)]


def test_ampliada_acompanha_a_peca_que_mudou(galpao, folhas, outro_modelo):  # noqa: F811
    p, _e = galpao
    s = Sessao(folhas["PM.3"])
    s.fazer(mp.alterar(s.doc, "corte A", escala=5))
    r, novo = _refeito(outro_modelo, p.criterios, s.gravado())
    assert r.mudou and mp.ler(novo, "corte A").escala == 5
    dela = set(pj.objetos_da_vista(novo, "corte A"))
    assert dela and mr.refazer(outro_modelo, p.criterios, novo).igual


def test_voltar_a_escala_da_folha(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.fazer(mp.alterar(s.doc, "corte A", escala=2))
    s.fazer(mp.alterar(s.doc, "corte A", escala=5, escala_escrita=False))
    assert "ampliadas" not in s.doc.aplicacao and _lados(s.vista("corte A")) == pytest.approx([0.165, 0.340], abs=1e-3)
    assert not any(t.startswith("ESCALA 1:") for t in _textos(s.doc.objetos))
    dtl._aplicacao_sem_objetos(s.doc)


# --- o título -----------------------------------------------------------------------------------------------------------------
def test_titulo_da_vista_que_nao_tinha(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    assert mp.ler(s.doc, "alma").titulo == ""
    s.fazer(mp.alterar(s.doc, "alma", titulo="ELEVAÇÃO", escala_escrita=True))
    p = mp.ler(s.doc, "alma")
    assert (p.titulo, p.escala_escrita) == ("ELEVAÇÃO", True) and {"ELEVAÇÃO", "ESCALA 1:5"} <= set(_textos(_da(s, "alma")))
    s.fazer(mp.alterar(s.doc, "alma", titulo="", escala_escrita=False))
    assert len(s.doc.objetos) == len(s.original.objetos)
    with pytest.raises(cd.ComandoRecusado, match="nada mudou"):
        mp.alterar(s.doc, "alma", titulo="")


# --- a vista criada no editor -------------------------------------------------------------------------------------------------
def test_corte_criado_muda_de_escala_e_do_que_mostra(galpao, folhas, pecas):  # noqa: F811
    s, _n = _corte_da_viga(folhas, pecas)
    refazer = _refazer(s, galpao)
    s.fazer(mp.alterar(s.doc, _criada(s), titulo="CORTE NO MEIO", escala=2, refazer=refazer))
    nome = _criada(s)
    p = mp.ler(s.doc, nome)
    assert (p.titulo, p.escala, p.escala_escrita, p.criada) == ("CORTE NO MEIO", 2, True, True)
    assert _lados(s.vista(nome)) == pytest.approx([0.4125, 0.850], abs=1e-3) and "ESCALA 1:2" in _textos(_da(s, nome))
    assert "165" in _textos(_da(s, nome))
    s.fazer(mp.alterar(s.doc, nome, cotas=False, ve=50.0, escala_escrita=False, refazer=refazer))
    p = mp.ler(s.doc, nome)
    assert (p.titulo, p.escala, p.cotas, p.ve, p.escala_escrita) == ("CORTE NO MEIO", 2, False, 50.0, False)
    assert "165" not in _textos(_da(s, nome)) and _lados(s.vista(nome)) == pytest.approx([0.4125, 0.775], abs=1e-3)      # sem a chapa: 310 mm
    gp, e = galpao
    r, _novo = _refeito(e, gp.criterios, s.gravado())
    assert r.igual


def test_detalhe_muda_de_escala(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    a = s.vista("alma")["caixa"]
    s.usar("Vista de detalhe", (a[0], a[3]), (a[0] + 0.05, a[3]), (2.0, -2.0), fator=2.0)
    s.fazer(mp.alterar(s.doc, _criada(s), escala=1, refazer=_refazer(s, galpao)))
    p = mp.ler(s.doc, _criada(s))
    assert (p.tipo, p.escala, p.titulo) == ("detalhe", 1, "DETALHE B") and "ESCALA 1:1" in _textos(s.doc.objetos)
    assert _lados(s.vista(_criada(s))) == pytest.approx([0.5, 0.5], abs=1e-6)                        # 2 × 50 mm × 5


def test_recusas(folhas, pecas):  # noqa: F811
    s, _n = _corte_da_viga(folhas, pecas)
    with pytest.raises(cd.ComandoRecusado, match="escala de 1:"):
        mp.alterar(s.doc, "alma", escala=0.01)
    with pytest.raises(cd.ComandoRecusado, match="criadas no editor"):
        mp.alterar(s.doc, "alma", cotas=False)
    with pytest.raises(cd.ComandoRecusado, match="pelo projeto"):
        mp.alterar(s.doc, _criada(s), escala=2)
    with pytest.raises(cd.ComandoRecusado, match="não está mais"):
        mp.ler(s.doc, "corte Z")


# --- na tela ------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def editor(qtbot, galpao, folhas):  # noqa: F811
    from estructo_ui.folha.editor_documento import janela_do_documento
    p, e = galpao
    w = janela_do_documento(copy.deepcopy(folhas["VM.1"]), projeto=p, edificio=e)
    qtbot.addWidget(w)
    w.resize(1500, 900)
    w.show()
    w.vista.enquadrar()
    w.confirmar = lambda _t: True
    return w


def _pixel(v, p):
    from PySide6.QtCore import QPointF
    q = v.canvas.mapFromScene(QPointF(*p))
    return QPointF(q)


def _vazio(v, nome: str):
    """Um pixel dentro da moldura da vista, sem objeto embaixo."""
    x0, y0, x1, y1 = v.molduras()[nome]
    a = 0.002
    return next(q for k in range(1, 100) if not v.objeto_no_pixel(q := _pixel(v, (x0 + a, y0 + (y1 - y0) * k / 100))) and v.vista_no_pixel(q) == nome)


def test_moldura_so_com_o_mouse_em_cima(editor):
    v = editor.vista
    assert v.vista_sob_o_mouse == "" and v._moldura is None
    v.mover_cursor(_vazio(v, "corte A"))
    item = v._moldura
    assert v.vista_sob_o_mouse == "corte A" and item.scene() is v.cena
    v.mover_cursor(_pixel(v, [(a + b) / 2 for a, b in zip(v.molduras()["corte A"][:2], v.molduras()["corte A"][2:])]))
    assert v._moldura is item                                # não pisca enquanto o mouse anda na mesma vista
    v.mover_cursor(_vazio(v, "alma"))
    assert v.vista_sob_o_mouse == "alma" and item.scene() is None
    v.apagar_pre_selecao()                                   # o mouse saiu do desenho
    assert v._moldura is None
    v.iniciar_ferramenta("Linha")
    v.mover_cursor(_pixel(v, (0.1, -0.7)))
    assert v._moldura is None


def test_botao_direito_na_moldura_abre_as_propriedades(editor):
    v, pedidas = editor.vista, []
    editor.perguntar_propriedades_da_vista = lambda p, nome: pedidas.append((p, nome)) or {"titulo": "SEÇÃO", "escala": 2.0, "escala_escrita": True}
    assert v.menu_de_contexto(_vazio(v, "corte A"))
    assert pedidas[0][1] == "corte A-A" and pedidas[0][0].escala == 5
    p = mp.ler(v.doc, "corte A")
    assert (p.titulo, p.escala) == ("SEÇÃO", 2) and editor.alterado()
    assert v.molduras()["corte A"][3] - v.molduras()["corte A"][1] > 0.85
    v.desfazer()
    assert not editor.alterado()
    ident = next(o.id for o in v.doc.objetos if o.anotacao is not None and o.anotacao.texto == "CORTE A-A")
    assert "Propriedades da vista…" in [t for t, _a in v.acoes_de_contexto(ident)]


def test_vista_criada_pela_janela(editor):
    from estructo_ui.folha.editor_metalica import CORTE
    v = editor.vista
    a = next(x["caixa"] for x in v.doc.aplicacao["projecoes"] if x["nome"] == "alma")
    assert v.iniciar_ferramenta(CORTE, peca=editor.peca_do_modelo())
    for q in ((a[0] + 0.1, a[1] - 0.02), (a[0] + 0.1, a[3] + 0.02), (a[0], a[1]), (2.0, -2.0)):
        v.clicar_ponto(q)
    nome = pj.CRIADA + v.doc.aplicacao["criadas"][0]["id"]
    editor.perguntar_propriedades_da_vista = lambda p, _n: {"titulo": p.titulo, "escala": 2.0, "escala_escrita": True, "cotas": True, "ocultas": False, "ve": 0.0}
    assert editor.propriedades_da_vista(nome)
    p = mp.ler(v.doc, nome)
    assert (p.escala, p.ocultas, p.titulo) == (2, False, "CORTE B-B")
    v.desfazer()
    assert mp.ler(v.doc, nome).escala == 5


def test_janela_das_propriedades(qtbot):
    from estructo_ui.janelas.desenho_metalica import JanelaPropriedadesDaVista
    j = JanelaPropriedadesDaVista(mp.Propriedades("corte A", "corte", "CORTE A-A", 5, False, False), "corte A-A", 5)
    qtbot.addWidget(j)
    assert j.valores() == {"titulo": "CORTE A-A", "escala": 5.0, "escala_escrita": False}
    j.escala.setEditText("1:2,5")
    assert j.valores() == {"titulo": "CORTE A-A", "escala": 2.5, "escala_escrita": True}
    j.escala.setEditText("grande")
    assert not j.botao_ok.isEnabled()
    j = JanelaPropriedadesDaVista(mp.Propriedades("criada x", "corte", "CORTE B-B", 5, False, True, ve=80.0), "corte B-B", 5)
    qtbot.addWidget(j)
    assert j.valores() == {"titulo": "CORTE B-B", "escala": 5.0, "escala_escrita": False, "cotas": True, "ocultas": True, "ve": 80.0}


# --- achados da revisão independente ----------------------------------------------------------------------------------------------
def _lugares(s) -> dict:
    return {o.id: [tuple(map(float, q)) for q in (o.primitiva or o.anotacao).pontos] for o in s.doc.objetos}


@pytest.mark.parametrize("nome", ["PM.2", "PM.3", "VM.1", "Chapa ch1"])
def test_a_escala_vai_e_volta_sem_nada_mudar_de_lugar(galpao, folhas, nome):  # noqa: F811
    p, e = galpao
    for v in [v["nome"] for v in pj.projecoes(folhas[nome])]:
        s, n = Sessao(folhas[nome]), folhas[nome].escala
        x, y = s.vista(v)["caixa"][0], s.vista(v)["caixa"][3]
        for escala in (4 * n, n / 2, 2 * n):
            s.fazer(mp.alterar(s.doc, v, escala=escala, escala_escrita=False))
            sairam = mr.originais(s.original, s.doc, s.acoes)
            textos = {o.id: o.anotacao.texto for o in s.doc.objetos if o.anotacao is not None}                      # MET.30f: as notas embaixo só andam
            assert all((x["anotacao"] is None or textos[x["id"]] == x["anotacao"]["texto"]) and x["id"] not in pj.vista_do_objeto(s.doc) for x in sairam)
            assert _refeito(e, p.criterios, s.gravado())[0].igual
        s.fazer(mp.alterar(s.doc, v, escala=n, escala_escrita=False))
        c = s.vista(v)["caixa"]
        if abs(c[0] - x) + abs(c[3] - y) > 1e-9:             # tinha ido para o lado
            for w in pj.vinculadas(s.doc, v):
                s.fazer(pj.mover_vista(s.doc, w, x - c[0], y - c[3]))
        assert mr.originais(s.original, s.doc, s.acoes) == []
        era = {o.id: [tuple(map(float, q)) for q in (o.primitiva or o.anotacao).pontos] for o in folhas[nome].objetos}
        for i, pontos in _lugares(s).items():
            assert pontos == [pytest.approx(q, abs=5e-6) for q in era[i]]


def test_detalhe_de_um_corte_que_mudou_de_escala_mostra_a_mesma_regiao(galpao, folhas, pecas):  # noqa: F811
    s, _n = _corte_da_viga(folhas, pecas)
    corte, c = _criada(s), s.vista(_criada(s))["caixa"]
    s.usar("Vista de detalhe", (c[0], c[3]), (c[0] + 0.05, c[3]), (4.0, -2.0), fator=2.0)
    detalhe, marcas = _criada(s), s.doc.aplicacao["criadas"][-1]["marcas"]
    for escala, raio in ((10, 0.025), (2, 0.125)):           # 50 mm da peça num desenho em 1:5
        s.fazer(mp.alterar(s.doc, corte, escala=escala, refazer=_refazer(s, galpao)))
        d = next(x for x in s.doc.aplicacao["criadas"] if pj.CRIADA + x["id"] == detalhe)
        assert d["raio"] == pytest.approx(raio) and mp.ler(s.doc, detalhe).escala == 2.5
        assert _lados(s.vista(detalhe)) == pytest.approx([0.2, 0.2], abs=1e-6)                      # 2 × 50 mm × 5/2,5
        assert [o.primitiva.raio for o in s.doc.objetos if o.id in marcas and o.primitiva is not None and o.primitiva.tipo == "Círculo"] == [pytest.approx(raio)]


def test_corte_criado_em_outra_escala_sem_a_escala_escrita(galpao, folhas, pecas):  # noqa: F811
    s, _n = _corte_da_viga(folhas, pecas)
    s.fazer(mp.alterar(s.doc, _criada(s), escala=2, escala_escrita=False, refazer=_refazer(s, galpao)))
    assert not mp.ler(s.doc, _criada(s)).escala_escrita


def test_modelo_mudado_pergunta_antes(editor, outro_modelo):  # noqa: F811
    from estructo_ui.folha.editor_metalica import CORTE
    v = editor.vista
    a = next(x["caixa"] for x in v.doc.aplicacao["projecoes"] if x["nome"] == "alma")
    assert v.iniciar_ferramenta(CORTE, peca=editor.peca_do_modelo())
    for q in ((a[0] + 0.1, a[1] - 0.02), (a[0] + 0.1, a[3] + 0.02), (a[0], a[1]), (2.0, -2.0)):
        v.clicar_ponto(q)
    v.doc.aplicacao["ancoras"]["corpos"][1][5] += 5.0        # como se a chapa de topo tivesse outra espessura quando se desenhou
    perguntas, antes = [], copy.deepcopy(v.doc)
    editor.confirmar = lambda t: perguntas.append(t) or False
    editor.perguntar_propriedades_da_vista = lambda p, _n: {"titulo": p.titulo, "escala": 2.0, "escala_escrita": True}
    assert not editor.propriedades_da_vista(pj.CRIADA + v.doc.aplicacao["criadas"][0]["id"])
    assert "mudou no modelo" in perguntas[0] and v.doc.objetos == antes.objetos


def test_janela_devolve_o_que_nao_se_mexeu(qtbot):
    from estructo_ui.janelas.desenho_metalica import JanelaPropriedadesDaVista
    p = mp.Propriedades("criada x", "corte", "CORTE B-B", 18.75, True, True, ve=66.5)
    j = JanelaPropriedadesDaVista(p, "corte B-B", 25)
    qtbot.addWidget(j)
    j.titulo.setText("OUTRO")
    assert (j.valores()["escala"], j.valores()["ve"]) == (18.75, 66.5) and not mp.pede_modelo(p, j.valores())
    for texto, escala in (("1:2.5", 2.5), ("1:2,5", 2.5), ("1:1.000", 1000.0), ("7.5", 7.5)):
        j.escala.setEditText(texto)
        assert j._escala() == escala


def test_vista_3d_muda_de_escala(galpao, folhas, pecas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], olhar="Isométrica SO", escala=20)
    antes = _lados(s.vista(_criada(s)))
    s.fazer(mp.alterar(s.doc, _criada(s), titulo="PERSPECTIVA", escala=10, refazer=_refazer(s, galpao)))
    p = mp.ler(s.doc, _criada(s))
    assert (p.tipo, p.titulo, p.escala) == ("3d", "PERSPECTIVA", 10) and _lados(s.vista(_criada(s))) == pytest.approx([2 * x for x in antes], abs=1e-3)
