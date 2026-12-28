"""MET.36: puxar a chapa da ligação pelas alças, digitar a cota e somar linhas de parafusos no desenho.

Contas à mão, com V1 em W 310 × 38,7 (d = 310 mm, bf = 165 mm) e parafusos de 3/4" (d = 19,05 mm). Os furos ficam a pelo menos 40 mm da borda e a
3 d = 57,2, que passa a 60 mm, entre si. Na sobra da chapa de topo cabem duas linhas quando ela tem 40 + 60 + 40 = 140 mm."""
import math

import pytest

from estructo.aplicacoes import puxar_ligacao as px
from estructo.modelo import ligacoes_modelo as lgm
from test_joelho_e_cumeeira_as4h import fazer as fazer_p, portico
from test_ligar_por_cliques_met36 import vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import fazer, g, tela  # noqa: F401 — fixtures
from test_tekla_componentes_tk5b import _inclinada


def abrir(g, x, peca="CH"):  # noqa: F811
    return px.abrir(g.e, x, x.parametros, peca)


def alca(ed, chave, k=0):
    return [a for a in ed.alcas if a.chave == chave][k]


def altura(chapa) -> float:
    ys = [q[1] for q in chapa.contorno]
    return round(1000 * (max(ys) - min(ys)), 1)


# --- as alças e as cotas ----------------------------------------------------------------------------------------------
def test_chapa_de_topo_tem_uma_alca_em_cada_lado(g):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    ed = abrir(g, x)
    assert sorted(a.chave for a in ed.alcas) == ["largura", "largura", "sobra_baixo", "sobra_cima"]
    # a largura é centrada: 10 mm puxados num lado são 20 mm de chapa; a sobra é só de um lado
    assert {a.chave: a.ganho for a in ed.alcas} == {"largura": 2.0, "sobra_cima": 1.0, "sobra_baixo": 1.0}
    assert alca(ed, "sobra_cima").direcao == pytest.approx((0, 0, 1)) and alca(ed, "sobra_baixo").direcao == pytest.approx((0, 0, -1))
    assert [round(m.valor) for m in ed.medidas if not m.chave] == [310]               # entre as sobras, a altura do perfil
    assert {m.chave: m.valor for m in ed.medidas if m.chave} == {"largura": 165.0, "sobra_cima": 15.0, "sobra_baixo": 15.0}
    assert [(c.chave, c.valor) for c in ed.contagens] == [("linhas", 3), ("colunas", 2)]


def test_alca_anda_de_5_em_5(g):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    ed = abrir(g, x)
    assert alca(ed, "sobra_cima").puxada(82.4) == 95.0                                # 15 + 82,4 = 97,4
    assert alca(ed, "largura").puxada(11.0) == 185.0                                  # 165 + 2 × 11 = 187


def test_cantoneiras_mudam_as_linhas_por_clique(g):  # noqa: F811
    """MET.28d: as linhas valem para a aba da viga e as duas do apoio."""
    [x] = fazer(g, lgm.CANTONEIRAS, g.v1, g.p1)
    ed = abrir(g, x, "PA")
    assert [c.chave for c in ed.contagens] == ["linhas"] and not ed.alcas
    nova = px.mudar(g.e, x, ed, "linhas", 2)
    assert [len(nova.feito.parafusos[k].lugares) for k in ("PF", "PA")] == [2, 4]


def test_cantoneira_se_puxa_no_comprimento(g):  # noqa: F811
    """MET.28j: 3 linhas a 75 mm e 40 mm às pontas são 230 mm, no meio da altura da viga: cada ponta anda metade do que o comprimento cresce."""
    [x] = fazer(g, lgm.CANTONEIRAS, g.v1, g.p1)
    for peca in ("CL", "CLB"):
        ed = abrir(g, x, peca)
        assert [(a.chave, a.valor, a.ganho, round(a.direcao[2], 6)) for a in ed.alcas] == [("altura", 230.0, 2.0, 1.0), ("altura", 230.0, 2.0, -1.0)]
        assert [round(a.ponto[2], 4) for a in ed.alcas] == [3.96, 3.73]               # 4000 − 40 e menos 230
        [m] = ed.medidas
        assert (m.chave, m.valor, round(1000 * (m.b[2] - m.a[2]), 3)) == ("altura", 230.0, 230.0)
        assert [(c.chave, c.valor) for c in ed.contagens] == [("linhas", 3)]


@pytest.mark.parametrize("comprimento, linhas", [(100, 1), (105, 2), (225, 2), (230, 3)])
def test_linhas_acompanham_a_cantoneira(g, comprimento, linhas):  # noqa: F811
    """Duas linhas cabem com 25 mm às pontas (NBR 8800, Tabela 14) e 2,7 · 19,05 = 51,4 entre si, que passa a 55: 105 mm. Três a 75 mm, com 40 às pontas, pedem 230."""
    [x] = fazer(g, lgm.CANTONEIRAS, g.v1, g.p1)
    nova = px.mudar(g.e, x, abrir(g, x, "CL"), "altura", float(comprimento))
    assert {k: c.espessura for k, c in nova.feito.chapas.items()} == {"CL": comprimento, "CLB": comprimento}
    assert [len(nova.feito.parafusos[k].lugares) for k in ("PF", "PA")] == [linhas, 2 * linhas]


def test_do_topo_dado_so_a_ponta_de_baixo_anda(g):  # noqa: F811
    [x] = fazer(g, lgm.CANTONEIRAS, g.v1, g.p1, altura=200.0, do_topo=40.0)
    [a] = abrir(g, x, "CL").alcas
    assert (a.ganho, round(a.direcao[2], 6)) == (1.0, -1.0)


def test_cantoneira_que_nao_cabe_diz_o_motivo(g):  # noqa: F811
    [x] = fazer(g, lgm.CANTONEIRAS, g.v3, g.v1)
    with pytest.raises(lgm.LigacaoInvalida, match="não cabe na altura livre"):
        px.mudar(g.e, x, abrir(g, x, "CL"), "altura", 180.0)


def test_cotas_dos_parafusos_das_cantoneiras(g):  # noqa: F811
    """O furo da viga a 50 mm do apoio e as colunas do apoio a 110, dos dois lados da alma."""
    [x] = fazer(g, lgm.CANTONEIRAS, g.v1, g.p1)
    da_viga, do_apoio = abrir(g, x, "PF"), abrir(g, x, "PA")
    assert {m.chave: round(m.valor, 1) for m in da_viga.medidas} == {"furo_na_viga": 50.0, "passos": 75.0, "borda": 40.0}
    assert {m.chave: round(m.valor, 1) for m in do_apoio.medidas} == {"entre_colunas": 110.0, "passos": 75.0, "borda": 40.0}
    nova = px.mudar(g.e, x, do_apoio, "entre_colunas", 120.0)
    ys = [p[1] for p in nova.feito.parafusos["PA"].lugares]
    assert 1000 * (max(ys) - min(ys)) == pytest.approx(120.0)
    de_cima = next(m for m in da_viga.medidas if m.chave == "passos" and m.indice == 0)
    nova = px.mudar(g.e, x, da_viga, "passos", 90.0, de_cima)
    zs = sorted({round(1000 * p[2], 1) for p in nova.feito.parafusos["PF"].lugares}, reverse=True)
    assert [a - b for a, b in zip(zs, zs[1:])] == pytest.approx([90.0, 75.0])
    # uma cantoneira só: a distância à quina informa, e não se digita
    g2 = fazer(g, lgm.CANTONEIRAS, g.v3, g.v1, lado=lgm.UM_LADO)[0]
    assert "entre_colunas" not in {m.chave for m in abrir(g, g2, "PA").medidas}


def test_com_furos_da_viga_em_frente_a_distancia_no_apoio_so_informa(g):  # noqa: F811
    """A viga em frente já abriu 2 das 5 linhas: digitar um vão entre as 3 que sobram faria a ligação perder linhas."""
    from estructo.modelo import elementos as el
    g.v1.perfil, g.v3.perfil = "W 610 × 101,0", "W 530 × 66,0"
    frente = el.Viga(nome="V4", pontos=[(3.0, 0.0), (3.0, -5.0)], perfil="W 530 × 66,0")
    g.mez.vigas.append(frente)
    fazer(g, lgm.CANTONEIRAS, frente, g.v1, linhas=2, do_topo=60.0)
    [x] = fazer(g, lgm.CANTONEIRAS, g.v3, g.v1)
    assert len(abrir(g, x, "PA").feito.parafusos["PA"].lugares) == 6
    assert "passos" not in {m.chave for m in abrir(g, x, "PA").medidas}
    assert len([m for m in abrir(g, x, "PF").medidas if m.chave == "passos"]) == 4


@pytest.mark.parametrize("tipo", [lgm.CANTONEIRAS, lgm.SIMPLES])
def test_borda_diminuida_para_caber_fica_ao_mudar_o_vao(g, tipo):  # noqa: F811
    """W 150 × 13,0: a macro põe 25 + 65 + 25. Com 60 digitados, 110 mm; com a borda de volta a 40 não caberia."""
    g.v3.perfil = "W 150 × 13,0"
    [x] = fazer(g, tipo, g.v3, g.v1)
    ed = abrir(g, x, "PF")
    nova = px.mudar(g.e, x, ed, "passos", 60.0, next(m for m in ed.medidas if m.chave == "passos"))
    assert (nova.feito.auto["passos"], nova.feito.auto["altura"]) == ("60", 110.0)


@pytest.mark.parametrize("sobra, linhas", [(15, 3), (60, 4), (100, 4), (135, 4), (140, 5), (199, 5), (200, 6)])
def test_linhas_acompanham_a_sobra(g, sobra, linhas):  # noqa: F811
    """Dentro do perfil ficam 3. Fora, uma linha de 60 mm (duas bordas) a 135, duas de 140 a 199 e três a partir de 40 + 2 × 60 + 40 = 200."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    nova = px.mudar(g.e, x, abrir(g, x), "sobra_cima", float(sobra))
    assert nova.feito.auto["linhas"] == linhas and altura(nova.feito.chapas["CH"]) == 310 + 15 + sobra
    assert len(nova.feito.parafusos["PF"].lugares) == 2 * linhas and not nova.feito.avisos


def test_linhas_dadas_crescem_do_mesmo_tanto(g):  # noqa: F811
    """D-3841: o usuário pôs 4 linhas onde a macro põe 3; com a sobra de 140 a macro ganha duas, e as dele também."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, linhas=4)
    ed = abrir(g, x)
    nova = px.mudar(g.e, x, ed, "sobra_cima", 140.0)
    assert nova.parametros["linhas"] == 6 and nova.feito.auto["linhas"] == 6
    assert px.mudar(g.e, x, px.abrir(g.e, x, nova.parametros, "CH"), "sobra_cima", 15.0).parametros["linhas"] == 4


def test_sem_mudar_de_linha_as_distancias_dadas_ficam(g):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, linhas=3, passos="80; 120", borda=75.0)
    v = px.mudar(g.e, x, abrir(g, x), "largura", 200.0).parametros
    assert (v["linhas"], v["passos"], v["borda"], v["largura"]) == (3, "80; 120", 75.0, 200.0)


def test_cota_entre_linhas_muda_so_o_vao_clicado(g):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    ed = abrir(g, x, "PF")
    vaos = [m for m in ed.medidas if m.chave == "passos"]
    assert [m.valor for m in vaos] == pytest.approx([105.0, 105.0])                                  # 340 − 2 × 65 = 210, em dois
    de_cima = next(m for m in vaos if m.indice == 0)
    assert de_cima.b[2] > vaos[1 - vaos.index(de_cima)].b[2]                          # o primeiro é o de cima
    v = px.mudar(g.e, x, ed, "passos", 90.0, de_cima).parametros
    assert (v["passos"], v["linhas"], v["borda"]) == ("90; 105", 3, 65.0)


def test_o_que_nao_cabe_diz_o_motivo(g):  # noqa: F811
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    with pytest.raises(lgm.LigacaoInvalida):
        px.mudar(g.e, x, abrir(g, x), "linhas", 12)


@pytest.mark.parametrize("tipo, pecas, peca, chaves", [
    (lgm.BASE, ("p1",), "CH", {"largura", "comprimento"}), (lgm.SIMPLES, ("v1", "p1"), "CH", {"largura", "altura"}),
    (lgm.CANTONEIRAS, ("v1", "p1"), "CL", {"altura"}), (lgm.CANTONEIRAS, ("v3", "v1"), "CLB", {"altura"}),
    (lgm.TALAS, ("v2",), "TA", {"altura", "colunas", "posicao"}), (lgm.EMENDA_TOPO, ("v2",), "CH", {"largura", "sobra_cima", "sobra_baixo", "posicao"}),
    (lgm.ENRIJECEDORES, ("v2",), "EN1A", {"largura", "altura", "posicao"}),
    (lgm.REFORCO, ("p3",), "RAA", {"alem_cima", "alem_baixo"})])
def test_todos_os_tipos_se_puxam(g, tipo, pecas, peca, chaves):  # noqa: F811
    acima_do_minimo = {"alem_cima": 200.0, "alem_baixo": 200.0} if tipo == lgm.REFORCO else {}         # o de sempre, 150, já é o mínimo da norma
    [x] = fazer(g, tipo, *(getattr(g, n) for n in pecas), **acima_do_minimo)
    ed = abrir(g, x, peca)
    assert {a.chave for a in ed.alcas} == chaves
    for a in ed.alcas:                                                                # e a alça anda para onde a chapa vai
        if a.inteiro:
            continue
        novo = px.mudar(g.e, x, ed, a.chave, a.valor - 10.0 * a.ganho)
        depois = next(b for b in px.completar(g.e, x, novo).alcas if (b.chave, b.direcao) == (a.chave, a.direcao))
        assert sum(1000 * (q - p) * d for p, q, d in zip(a.ponto, depois.ponto, a.direcao)) == pytest.approx(-10.0, abs=1.1)


def test_misula_se_puxa_na_altura_e_no_comprimento():
    g = portico()  # noqa: F811
    [x] = fazer_p(g, lgm.JOELHO, g.V1, g.C1, misula=lgm.MISULA_EMBAIXO)
    for peca in ("MM1", "MA1"):                                                       # pela mesa ou pela alma da mísula
        ed = px.abrir(g.e, x, x.parametros, peca)
        assert [a.chave for a in ed.alcas] == ["misula_h", "misula_l"]
        assert alca(ed, "misula_h").direcao == pytest.approx((0, 0, -1), abs=0.01) and alca(ed, "misula_l").direcao[0] > 0.9
    nova = px.mudar(g.e, x, ed, "misula_h", 400.0)
    assert nova.parametros["misula_h"] == 400.0
    assert px.abrir(g.e, x, x.parametros, "EN1").alcas == []                          # o enrijecedor segue os perfis


# --- na tela ----------------------------------------------------------------------------------------------------------
def criada(e, v):
    v.usar(lgm.TOPO)
    v.definir_selecao({e.pavimentos[1].vigas[0].id, e.pilares[0].id})
    v._atualizar_ligacao()
    assert v.aplicar_ligacao()
    v.quadro.grab()
    return e.ligacoes_metalicas[0]


def puxar(v, chave, mm, soltar=True):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    q = v.quadro
    onde, a = next((c, a) for c, a in q.editor._alcas if a.chave == chave)
    ate = q._t(tuple(p + mm / 1000 * d for p, d in zip(a.ponto, a.direcao)))
    QTest.mousePress(q, Qt.MouseButton.LeftButton, pos=onde.toPoint())
    for k in (0.4, 1.0):
        QTest.mouseMove(q, (onde + (ate - onde) * k).toPoint())
        QTest.qWait(5)
    if soltar:
        QTest.mouseRelease(q, Qt.MouseButton.LeftButton, pos=ate.toPoint())


def test_puxar_no_3d_refaz_ao_vivo_e_grava_ao_soltar(tela, vista):  # noqa: F811
    j = tela[0]
    e, v = vista
    x = criada(e, v)
    antes = dict(x.parametros)
    puxar(v, "sobra_cima", 145.0, soltar=False)
    ao_vivo = v.quadro.editor.edicao
    assert ao_vivo.feito.auto["linhas"] == 5 and e.ligacoes_metalicas[0].parametros == antes      # vê-se antes de o modelo mudar
    v.quadro.grab()
    puxar(v, "sobra_cima", 0.0)
    x = e.ligacoes_metalicas[0]
    assert x.parametros["sobra_cima"] == pytest.approx(160.0, abs=5.0) and v.painel_ligacao.campos["sobra_cima"].valor() == x.parametros["sobra_cima"]
    assert len(e.parafusos_metalicos[0].lugares) == 10
    j.pilha_desfazer.undo()                                                           # um gesto, um Ctrl+Z
    assert e.ligacoes_metalicas[0].parametros == antes


def test_puxar_a_cantoneira_no_3d(tela, vista):  # noqa: F811
    e, v = vista
    v.usar(lgm.CANTONEIRAS)
    v.definir_selecao({e.pavimentos[1].vigas[0].id, e.pilares[0].id})
    v._atualizar_ligacao()
    assert v.aplicar_ligacao()
    v._peca_clicada(e.ligacoes_metalicas[0].criadas["CL"], False)
    v.quadro.grab()
    puxar(v, "altura", -30.0, soltar=False)
    ao_vivo = v.quadro.editor.edicao
    comprimento = ao_vivo.parametros["altura"]
    assert comprimento == pytest.approx(170.0, abs=10.0) and ao_vivo.feito.auto["linhas"] == 2 and e.ligacoes_metalicas[0].parametros["altura"] is None
    v.quadro.grab()
    puxar(v, "altura", 0.0)
    assert e.ligacoes_metalicas[0].parametros["altura"] == comprimento
    tela[0].pilha_desfazer.undo()
    assert e.ligacoes_metalicas[0].parametros["altura"] is None


def test_esc_no_meio_do_arraste_nao_muda_nada(vista):  # noqa: F811
    e, v = vista
    antes = dict(criada(e, v).parametros)
    puxar(v, "largura", 30.0, soltar=False)
    v._esc()
    assert e.ligacoes_metalicas[0].parametros == antes and v.ligacao is not None and v.quadro.editor.peca is None
    assert v.quadro.editor.edicao.parametros["largura"] is None and not v.quadro.editor.esconde


def test_clicar_na_cota_digitar_e_enter(vista):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    e, v = vista
    criada(e, v)
    v.show()
    editor = v.quadro.editor
    r, _m = next((r, m) for r, m in editor._cotas if m.chave == "largura")
    QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=r.center().toPoint())
    assert editor.campo.isVisible() and editor.campo.text() == "165"
    editor.campo.setText("200")
    QTest.keyClick(editor.campo, Qt.Key.Key_Return)
    assert e.ligacoes_metalicas[0].parametros["largura"] == 200.0 and not editor.campo.isVisible()
    assert len(e.ligacoes_metalicas) == 1 and not v.tipo_da_ligacao                   # o Enter da cota não repete a ferramenta
    v._cota_digitada(next(m for _r, m in editor._cotas if m.chave == "largura") if editor._cotas else _m, "vinte")
    assert "milímetros" in v.statusBar().currentMessage()


def test_mais_e_menos_linhas_no_desenho(vista):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    e, v = vista
    x = criada(e, v)
    v._peca_clicada(x.criadas["PF"], False)
    v.quadro.grab()
    r = next(r for r, chave, n in v.quadro.editor._botoes if (chave, n) == ("linhas", 4))
    QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=r.center().toPoint())
    assert e.ligacoes_metalicas[0].parametros["linhas"] == 4 and len(e.parafusos_metalicos[0].lugares) == 8


def test_escrava_nao_se_puxa(vista):  # noqa: F811
    from estructo.modelo import ligacoes_iguais as lgi
    e, v = vista
    x = criada(e, v)
    outro = next(p for p in e.pilares[1:] if lgi.copias(e, x, sorted((e.pavimentos[1].vigas[0].id, p.id)), True)[0])
    v.copiar_ligacao(True)
    v._peca_clicada(e.pavimentos[1].vigas[0].id, False)
    v._peca_clicada(outro.id, False)
    assert v.aplicar_ligacao()
    v._esc()
    escrava = next(q for q in e.ligacoes_metalicas if q.id != x.id)
    v._peca_clicada(escrava.criadas["CH"], False)
    assert v.quadro.editor.edicao is None
    v._peca_clicada(x.criadas["CH"], False)
    assert v.quadro.editor.edicao is not None


def test_clique_no_meio_da_chapa_escolhe_a_chapa(vista):  # noqa: F811
    e, v = vista
    x = criada(e, v)
    c = next(c for c in e.chapas_metalicas if c.id == x.criadas["CH"])
    v.quadro.camera.escala = 1500.0
    v.quadro.camera.alvo = c.origem
    xs, ys = zip(*c.contorno)
    from estructo.aplicacoes import estrutura_3d as e3
    ponto = c.ponto(min(xs) + 0.02, (min(ys) + max(ys)) / 2 + 0.0525)                # entre duas linhas de parafusos
    assert e3.peca_na_tela(v.quadro.conteudo, v.quadro.camera, v.quadro.camera.na_tela(ponto)).id == c.id


# --- a chapa simples inclinada com a viga, que sobe ou desce 1 m em 3 m: 1 mm na borda são √10/3 = 1,0541 a prumo -----------------------
def mm(m):
    return [round(1000 * (b - a), 1) for a, b in zip(m.a, m.b)]


@pytest.mark.parametrize("sentido", (1, -1))
@pytest.mark.parametrize("colunas, largura, altura_", ((1, 90.0, 234.3), (2, 165.0, 259.3)))
def test_cotas_e_alcas_da_chapa_inclinada(g, sentido, colunas, largura, altura_):  # noqa: F811
    """A largura cota-se na horizontal e a altura, a prumo: 3 linhas a 75, 40 às bordas (150 + 2 · 40 · 1,0541 = 234,3), e mais 25 que a viga anda entre
    as colunas a 75. As linhas da viga ficam no meio dela, e a altura cresce para os dois lados; a largura, só para o da viga."""
    [x] = fazer(g, lgm.SIMPLES, _inclinada(g, sentido), g.p2, dentro=True, inclinada=True, colunas=colunas, linhas=3, passos="75")
    ed = abrir(g, x)
    assert [(a.chave, a.ganho, round(a.direcao[0], 3), round(a.direcao[2], 3)) for a in ed.alcas] == [("largura", 1.0, 1, 0), ("altura", 2.0, 0, 1), ("altura", 2.0, 0, -1)]
    assert {m.chave: (round(m.valor, 1), mm(m)) for m in ed.medidas} == {"largura": (largura, [largura, 0, 0]), "altura": (altura_, [0, 0, altura_])}
    chapa = ed.feito.chapas["CH"]
    cantos = [chapa.ponto(*q) for q in chapa.contorno]
    [alta] = [m for m in ed.medidas if m.chave == "altura"]
    x0 = min(p[0] for p in cantos)
    assert sorted(p[2] for p in cantos if abs(p[0] - x0) < 1e-6) == pytest.approx([alta.a[2], alta.b[2]], abs=1e-6)
    nova = px.mudar(g.e, x, ed, "largura", alca(ed, "largura").puxada(20.0))
    assert max(q[0] for q in nova.feito.chapas["CH"].contorno) - max(q[0] for q in chapa.contorno) == pytest.approx(0.020)


@pytest.mark.parametrize("sentido", (1, -1))
@pytest.mark.parametrize("colunas", (1, 2))
def test_vaos_e_borda_da_chapa_inclinada(g, sentido, colunas):  # noqa: F811
    """De cima para baixo, 60 e 80; a borda de 35 é perpendicular à viga."""
    [x] = fazer(g, lgm.SIMPLES, _inclinada(g, sentido), g.p2, dentro=True, inclinada=True, colunas=colunas, passo_colunas=70.0, linhas=3, passos="60; 80", borda=35.0)

    def niveis(ed):
        zs = sorted({round(1000 * q[2], 1) for q in ed.feito.parafusos["PF"].lugares}, reverse=True)
        return [round(a - b) for a, b in zip(zs, zs[1:])]
    ed = abrir(g, x, "PF")
    assert niveis(ed) == [60, 80]
    vaos = {round(m.valor): m for m in ed.medidas if m.chave == "passos"}
    for vao, novo, fica in ((80, 85.0, [60, 85]), (60, 65.0, [65, 80])):
        assert niveis(px.mudar(g.e, x, ed, "passos", novo, vaos[vao])) == fica
    [borda] = [m for m in ed.medidas if m.chave == "borda"]
    assert borda.valor == pytest.approx(35.0, abs=0.01) and math.dist(borda.a, borda.b) == pytest.approx(0.035, abs=1e-5)
    # perpendicular à viga: 1 na horizontal para 3 a prumo, para trás na que sobe e para a frente na que desce
    assert (borda.b[0] - borda.a[0]) / (borda.b[2] - borda.a[2]) == pytest.approx(-sentido / 3, abs=1e-4)


def test_linhas_na_chapa_inclinada_de_altura_dada(g):  # noqa: F811
    """190 de altura, menos 2 · 35 · 1,0541 de bordas e 23,3 que a viga sobe em 70: 92,9 para os furos, 92 num vão ou 46 em cada um de dois."""
    [x] = fazer(g, lgm.SIMPLES, _inclinada(g), g.p2, dentro=True, inclinada=True, colunas=2, passo_colunas=70.0, altura=190.0, borda=35.0)
    ed = abrir(g, x, "PF")
    assert [px.mudar(g.e, x, ed, "linhas", n).parametros["passos"] for n in (2, 3)] == ["92", "46"]
