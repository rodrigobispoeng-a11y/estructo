"""MET.36b: mudar a perna clicando na solda, ver os choques em vermelho e pôr o enrijecedor no ponto, sem sair do 3D.

Contas à mão no galpão da MET.28: V1 e V2 em W 310 × 38,7 (d = 310, bf = 165, tw = 5,8, tf = 9,7 mm), pilares W 250 × 73, V3 chegando no meio da V1."""
import math

import pytest

from estructo.aplicacoes import choques_da_ligacao as ch
from estructo.aplicacoes import enrijecer_no_ponto as en
from estructo.aplicacoes import puxar_ligacao as px
from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from test_joelho_e_cumeeira_as4h import fazer as fazer_p, portico
from test_ligar_por_cliques_met36 import clicar, enter, vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import fazer, g, tela  # noqa: F401 — fixtures


# --- a solda ----------------------------------------------------------------------------------------------------------
def test_cordoes_da_chapa_simples_correm_na_altura_dela(g):  # noqa: F811
    """A chapa presa à alma por dois filetes: dois segmentos verticais da altura da chapa, um de cada lado, à distância da espessura."""
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1, altura=150.0, espessura=8.0)
    [s] = sd.da_ligacao(g.e, x)
    assert len(s.linhas) == 2 and s.filete and not s.curta
    for a, b in s.linhas:
        assert abs(a[2] - b[2]) == pytest.approx(0.150, abs=1e-6) and a[:2] == pytest.approx(b[:2])
    (a, _), (b, _) = s.linhas
    assert ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 == pytest.approx(0.008, abs=1e-6)


def test_perna_vazia_e_a_minima_da_norma(g):  # noqa: F811
    """Tabela da 6.2.6.2.1: parte mais fina acima de 6,35 e até 12,5 mm, filete de 5 mm; até 6,35 mm, 3 mm."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=12.5)
    [s] = sd.da_ligacao(g.e, x)
    assert (s.perna, s.minima) == (5.0, 5.0)
    [y] = fazer(g, lgm.ENRIJECEDORES, g.v2, espessura=6.3)
    assert sd.da_ligacao(g.e, y)[0].minima == 3.0


def test_mudar_a_perna_muda_a_solda_clicada(g):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    [s] = sd.da_ligacao(g.e, x)
    assert sd.quem_manda(g.e, x, s) == ("perna", 0)
    v = sd.com_perna(g.e, x, x.parametros, s, 8.0)
    assert [q.perna for q in px.feito_com(g.e, x, v).soldas.values()] == [8.0]
    assert sd.com_perna(g.e, x, v, s, None)["perna"] is None


@pytest.mark.parametrize("valor", [2.9, 50.1])
def test_perna_fora_dos_limites_nao_passa(g, valor):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    [s] = sd.da_ligacao(g.e, x)
    with pytest.raises(lgm.LigacaoInvalida, match="de 3 a 50 mm"):
        sd.com_perna(g.e, x, x.parametros, s, valor)


def test_no_joelho_a_mesa_e_a_alma_tem_pernas_diferentes():
    """D-3843: a macro do pórtico tem uma perna para as mesas e outra para as almas."""
    p = portico()
    [x] = fazer_p(p, lgm.JOELHO, p.V1, p.C1, misula=lgm.MISULA_EMBAIXO)
    soldas = sd.da_ligacao(p.e, x)
    quem = {s.par: sd.quem_manda(p.e, x, s) for s in soldas}
    assert {c for c, _n in quem.values()} == {"perna_mesa", "perna"}
    da_mesa = next(s for s in soldas if quem[s.par][0] == "perna_mesa")
    v = sd.com_perna(p.e, x, x.parametros, da_mesa, 10.0)
    antes, depois = (px.feito_com(p.e, x, q) for q in (x.parametros, v))
    de = lambda f: {(s.principal, i): s.perna for s in f.soldas.values() for i in s.secundarias}  # noqa: E731
    mudaram = {par for par, perna in de(depois).items() if de(antes)[par] != perna}
    assert mudaram and all(de(depois)[par] == 10.0 for par in mudaram)
    n = sum(any((s.principal, i) in mudaram for i in s.secundarias) for s in antes.soldas.values())
    assert n == quem[da_mesa.par][1] + 1


def test_todas_as_soldas_do_joelho_aparecem():
    """A mesa inclinada da mísula toca a chapa e a viga só pela quina: o cordão vai na borda dela, com a largura da mesa, 165 mm."""
    p = portico()
    [x] = fazer_p(p, lgm.JOELHO, p.V1, p.C1, misula=lgm.MISULA_EMBAIXO)
    soldas = sd.da_ligacao(p.e, x)
    assert {s.id for s in soldas} == {s.id for s in p.e.soldas_metalicas} and len(soldas) == 8
    mesa = x.criadas["MM1"]
    da_quina = [s.linhas for s in soldas if mesa in s.par and len(s.linhas) == 1]
    assert len(da_quina) == 2
    for [(a, b)] in da_quina:
        assert sum((m - n) ** 2 for m, n in zip(a, b)) ** 0.5 == pytest.approx(0.165, abs=1e-6)
    (a, _), (b, _) = da_quina[0][0], da_quina[1][0]
    assert abs(a[0] - b[0]) > 0.5                                                     # uma em cada ponta da mísula


def test_mesa_da_misula_em_bisel_mostra_os_dois_cordoes():
    """Em bisel a borda encosta inteira (D-4001): um cordão em cada canto da espessura, à distância t / cos φ, os dois com os 165 mm da mesa."""
    p = portico()
    [x] = fazer_p(p, lgm.JOELHO, p.V1, p.C1, misula=lgm.MISULA_EMBAIXO, misula_bisel=True)
    mesa = next(c for c in p.e.chapas_metalicas if c.id == x.criadas["MM1"])
    achados = [s.linhas for s in sd.da_ligacao(p.e, x) if mesa.id in s.par and len(s.linhas) == 2 and abs(math.dist(*s.linhas[0]) - 0.165) < 1e-6]
    assert len(achados) == len(mesa.biseis) == 1                                      # a do pilar; a da viga segue no esquadro
    for (a, b), (c, d) in achados:
        assert math.dist(a, b) == pytest.approx(math.dist(c, d), abs=1e-6)
        assert any(math.dist(a, c) == pytest.approx(mesa.espessura / 1000 / math.cos(math.radians(g)), abs=1e-4) for _lado, g in mesa.biseis)


def test_enrijecedor_do_pilar_tem_perna_propria(g):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.vc, g.p3)
    soldas = sd.da_ligacao(g.e, x)
    do_pilar = next(s for s in soldas if s.par[0] == g.p3.id and sd.quem_manda(g.e, x, s)[0] != "perna")
    assert sd.quem_manda(g.e, x, do_pilar)[0] == "perna_enrijecedor"
    v = sd.com_perna(g.e, x, x.parametros, do_pilar, 9.0)
    pernas = {k: s.perna for k, s in px.feito_com(g.e, x, v).soldas.items()}
    assert {p for k, p in pernas.items() if k.startswith("SE")} == {9.0} and pernas["S"] == 0.0          # a da chapa segue automática


# --- os choques -------------------------------------------------------------------------------------------------------
def test_choque_do_enrijecedor_com_a_viga_que_chega(g):  # noqa: F811
    """V3 encosta na alma da V1 a 3,0 m do começo; ali o enrijecedor daquele lado cruza a alma da V3 (tw da V3). Longe, não bate em nada."""
    x = en.enrijecedor(g.e, g.v1.id, 1500.0)
    assert ch.da_ligacao(g.e, x, px.feito_com(g.e, x, x.parametros)) == []
    centro = next(m.s for r in en.retas(g.e, g.v1.id) for m in r.marcas if m.nome == "na alma de V3")
    x = en.enrijecedor(g.e, g.v1.id, 1000 * centro)
    [c] = ch.da_ligacao(g.e, x, px.feito_com(g.e, x, x.parametros))
    assert c.com == "V3" and len(c.chaves) == 1 and c.linhas and ch.nomes([c]) == "V3"


def test_choques_iguais_aos_da_conferencia_do_modelo(g):  # noqa: F811
    """O recorte em volta da ligação acha os mesmos casos que a conferência do modelo inteiro."""
    from estructo.aco import conferencia_modelo as cf
    fazer(g, lgm.TOPO, g.v1, g.p1)
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v1)
    minhas = {i: k for k, i in x.criadas.items()}
    todos = {(frozenset(minhas[i] for i in c.pecas if i in minhas), c.texto) for c in cf.conferir(g.e) if c.tipo == cf.CHOQUE and minhas.keys() & set(c.pecas)}
    assert todos == {(frozenset(c.chaves), c.texto) for c in ch.da_ligacao(g.e, x, px.feito_com(g.e, x, x.parametros))} != set()


def test_choque_nao_mexe_no_edificio(g):  # noqa: F811
    import copy
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v1)
    antes = copy.deepcopy(g.e)
    ch.da_ligacao(g.e, x, px.feito_com(g.e, x, {**x.parametros, "posicao": 1000.0}))
    assert g.e == antes


def test_nomes_do_que_bate():
    c = [ch.Choque(n, "", (), (), ()) for n in ("V1", "V2", "V1", "V3", "V4")]
    assert ch.nomes(c[:1]) == "V1" and ch.nomes(c[:3]) == "V1 e V2" and ch.nomes(c) == "V1, V2, V3 e mais 1"


# --- o enrijecedor no ponto -------------------------------------------------------------------------------------------
def test_no_pilar_prende_nas_mesas_da_viga(g):  # noqa: F811
    """V1 com o topo a 4,00 m: a mesa de cima tem o centro 9,7/2 mm abaixo e a de baixo 310 − 9,7/2 mm abaixo."""
    marcas = {m.nome: m.s for m in en.retas(g.e, g.p1.id)[0].marcas if m.s < 5.0}
    assert marcas["na mesa de cima de V1"] == pytest.approx(4.0 - 0.00485, abs=1e-4)
    assert marcas["na mesa de baixo de V1"] == pytest.approx(4.0 - 0.310 + 0.00485, abs=1e-4)


def test_cursor_prende_perto_e_arredonda_longe():
    r = en.Reta((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 6.0, (en.Marca(3.0, "no meio"),))
    em = lambda s: en.lugar([r], lambda *_a: (s, 0.0), 0.01, 0.03)  # noqa: E731
    assert (em(2.98).posicao, em(2.98).onde) == (3000.0, "no meio")
    assert (em(1.2345).posicao, em(1.2345).onde) == (1230.0, "") and em(1.2345).ponto == pytest.approx((1.23, 0, 0))
    assert em(9.0).posicao == 6000.0 and en.lugar([r], lambda *_a: None, 0.01, 0.03) is None


# --- na tela ----------------------------------------------------------------------------------------------------------
def meio_da_solda(s):
    a, b = max(s.linhas, key=lambda r: sum((p - q) ** 2 for p, q in zip(*r)))
    return tuple((p + q) / 2 for p, q in zip(a, b))


def no_ponto(v, p, escala=700.0):
    v.quadro.camera.alvo, v.quadro.camera.escala = p, escala
    v.quadro.grab()


def esperar():
    from PySide6.QtTest import QTest
    QTest.qWait(30)


def test_clicar_na_solda_e_mudar_a_perna(vista):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    e, v = vista
    v1, p1 = (next(q for q in ps.pecas(e).values() if q[1].nome == n)[1] for n in ("V1", "P1"))
    assert v.executor(lgm.lancar(e, _candidata(e, lgm.TOPO, v1, p1)))
    v.recarregar()
    v.usar("selecionar")
    [x] = e.ligacoes_metalicas
    [s] = sd.da_ligacao(e, x)
    no_ponto(v, meio_da_solda(s))
    v._mostrar_ligacao(x)
    v.quadro.grab()
    clicar(v, meio_da_solda(s))
    editor = v.quadro.editor
    assert editor.solda.par == s.par and editor.edicao is None and "automática" in editor.da_solda
    v.quadro.grab()
    mais = next(r for r, chave, n in editor._botoes if n == 6.0)
    QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=mais.center().toPoint())
    assert e.ligacoes_metalicas[0].parametros["perna"] == 6.0 and e.soldas_metalicas[0].perna == 6.0
    v.quadro.grab()
    assert v.quadro.editor.solda.perna == 6.0                                         # segue escolhida, com o valor novo
    editor.abrir_campo(editor._cotas[-1][1], editor._cotas[-1][0])
    editor.campo.setText("4")
    QTest.keyClick(editor.campo, Qt.Key.Key_Return)
    assert e.soldas_metalicas[0].perna == 4.0 and "abaixo da mínima de 5 mm" in v.quadro.editor.da_solda
    editor._cota = px.Medida((), (), (), 4.0, "", "perna da solda")
    editor._digitou("")
    assert e.ligacoes_metalicas[0].parametros["perna"] is None
    v._esc()
    assert v.quadro.editor.solda is None and v.ligacao is not None


def _candidata(e, tipo, *pecas, **valores):
    from estructo.aplicacoes.ligar_pecas import candidatas
    return candidatas(e, tipo, [p.id for p in pecas], {**lgm.padroes(tipo), **valores})


def test_solda_feita_a_mao_muda_com_um_clique(vista):  # noqa: F811
    """A solda do comando «Soldar» não tem macro: o clique nela escolhe, e a perna muda na própria solda."""
    from estructo.modelo import comandos as cm
    e, v = vista
    v1, p1 = (next(q for q in ps.pecas(e).values() if q[1].nome == n)[1] for n in ("V1", "P1"))
    assert v.executor(cm.criar(e, ps.SoldaMetalica(principal=p1.id, secundarias=[v1.id], perna=6.0)))
    v.recarregar()
    v.usar("selecionar")
    s = next(iter(sd.da_peca(e, v1.id)), None)
    assert s is not None
    no_ponto(v, meio_da_solda(s))
    clicar(v, meio_da_solda(s))
    assert v.ligacao is None and v.quadro.editor.solda.id == s.id
    v.quadro.grab()
    v.quadro.editor.contagem.emit("perna da solda", 8.0)
    assert e.soldas_metalicas[0].perna == 8.0 and v.quadro.editor.solda.perna == 8.0
    v._esc()
    assert v.quadro.editor.solda is None


def test_enrijecedor_no_ponto_do_3d(vista):  # noqa: F811
    e, v = vista
    v1 = next(q for q in ps.pecas(e).values() if q[1].nome == "V1")[1]
    [r] = en.retas(e, v1.id)
    onde = lambda s: tuple(a + s * c for a, c in zip(r.inicio, r.eixo))  # noqa: E731
    no_ponto(v, onde(1.5), 300.0)
    v.usar(lgm.ENRIJECEDORES)
    esperar()                                                                         # o painel abre e o desenho encolhe
    v._passou(v.quadro._t(onde(1.5)).toTuple())
    esperar()
    linhas, _p, texto = v.quadro.editor.fantasma
    assert linhas and texto.startswith("a 1.500 mm do começo")
    clicar(v, onde(1.0))
    clicar(v, onde(1.5))                                                              # outro clique na mesma peça muda o ponto
    assert v.selecao == {v1.id} and v.painel_ligacao.valores()["posicao"] == 1500.0
    enter(v)
    [x] = e.ligacoes_metalicas
    assert x.parametros["posicao"] == 1500.0 and [a.chave for a in v.quadro.editor.edicao.alcas if a.chave == "posicao"]
    v.usar(lgm.ENRIJECEDORES)
    assert v.painel_ligacao.valores()["posicao"] is None                              # o próximo não nasce em cima deste


def test_choque_aparece_ao_puxar(vista):  # noqa: F811
    e, v = vista
    v1 = next(q for q in ps.pecas(e).values() if q[1].nome == "V1")[1]
    s = next(m.s for r in en.retas(e, v1.id) for m in r.marcas if m.nome == "na alma de V3")
    assert v.executor(lgm.lancar(e, [en.enrijecedor(e, v1.id, 1000 * s - 500)]))
    v.recarregar()
    v.usar("selecionar")
    [x] = e.ligacoes_metalicas
    v._mostrar_ligacao(x, escolher=True)
    esperar()
    editor = v.quadro.editor
    assert editor.choques == []
    alca = next(a for a in editor.edicao.alcas if a.chave == "posicao")
    editor.peca = alca
    v._alca_puxada(alca, 500.0 * (1 if alca.ganho > 0 else -1))
    esperar()
    esperar()
    assert ch.nomes(editor.choques) == "V3" and editor.batem
    v._largar_alca()
    esperar()
    assert editor.choques == [] and x.parametros["posicao"] == 1000 * s - 500


def test_enrijecedor_aqui_pelo_botao_direito(tela, vista):  # noqa: F811
    j, e, v = tela
    v1 = next(q for q in ps.pecas(e).values() if q[1].nome == "V1")[1]
    [r] = en.retas(e, v1.id)
    p = tuple(a + 2.0 * c for a, c in zip(r.inicio, r.eixo))
    no_ponto(v, p, 300.0)
    v.usar("selecionar")
    v.quadro_3d.ultimo_menu = v.quadro._t(p).toTuple()
    menu = j.menu_da_vista_de_trabalho(v, v1.id)
    next(a for a in menu.actions() if a.text() == "Enrijecedor aqui").trigger()
    [x] = e.ligacoes_metalicas
    assert x.parametros["posicao"] == 2000.0 and v.ligacao.id == x.id


def test_em_planta_o_clique_no_pilar_continua_do_pilar(vista):  # noqa: F811
    """As soldas da placa de base, na cota 0, caem na planta sobre o pilar: o clique é dele."""
    from estructo.modelo import vistas_trabalho as vt
    e, v = vista
    p1 = next(q for q in ps.pecas(e).values() if q[1].nome == "P1")[1]
    assert v.executor(lgm.lancar(e, _candidata(e, lgm.BASE, p1)))
    v.recarregar()
    v.abrir_vista(next(q for q in v.vistas if q.grupo == vt.PLANTA))
    v.usar("selecionar")
    v.quadro.grab()
    s = sd.da_peca(e, p1.id)[0]
    from PySide6.QtCore import QPointF
    for a, _b in s.linhas:
        v.quadro.ultimo_clique = QPointF(v.quadro.editor.na_tela(a))
        v._peca_clicada(p1.id, False)
        assert v.ligacao is None and v.selecao == {p1.id} and v.quadro.editor.solda is None


def test_escolher_outra_coisa_larga_a_solda(vista):  # noqa: F811
    from estructo.modelo import comandos as cm
    e, v = vista
    v1, p1 = (next(q for q in ps.pecas(e).values() if q[1].nome == n)[1] for n in ("V1", "P1"))
    assert v.executor(cm.criar(e, ps.SoldaMetalica(principal=p1.id, secundarias=[v1.id], perna=6.0)))
    v.recarregar()
    v.usar("selecionar")
    for largar in (lambda: v._janela_escolheu({v1.id}, [], False), lambda: v._nos_escolhidos([(0.0, 0.0, 0.0)], False)):
        v._escolher_solda(sd.da_peca(e, v1.id)[0])
        assert v.quadro.editor.solda is not None
        largar()
        assert v.quadro.editor.solda is None and v.solda_escolhida is None


def test_ctrl_nao_leva_a_posicao_para_as_outras(vista):  # noqa: F811
    from PySide6.QtCore import QPointF
    e, v = vista
    v1, v2 = (next(q for q in ps.pecas(e).values() if q[1].nome == n)[1] for n in ("V1", "V2"))
    v.usar(lgm.ENRIJECEDORES)
    esperar()
    [r] = en.retas(e, v1.id)
    v.quadro.ultimo_clique = QPointF(v.quadro._t(tuple(a + 1.5 * c for a, c in zip(r.inicio, r.eixo))))
    v._peca_clicada(v1.id, False)
    assert v.painel_ligacao.valores()["posicao"] is not None
    v._peca_clicada(v2.id, True)
    assert v.selecao == {v1.id, v2.id} and v.painel_ligacao.valores()["posicao"] is None
    assert v.aplicar_ligacao() and [x.parametros["posicao"] for x in e.ligacoes_metalicas] == [None, None]
