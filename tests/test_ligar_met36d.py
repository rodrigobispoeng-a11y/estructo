"""MET.36d: a alça da posição prende nas marcas do cursor, o enrijecedor avulso entra na peça de altura variável e uma solda pode ter perna só dela.

Contas à mão no pórtico da AS.4h: pilar em x = 0, viga a subir 1 m em 10 m desde (0; 6). W 310 × 38,7: d 310, bf 165, tw 5,8, tf 9,7 mm; o de altura
variável vai de 300 a 800 mm (pilar) ou de 800 a 400 (viga), com bf 200, tw 8 e tf 12,5."""
import math

import numpy as np
import pytest

from estructo.aco.conjuntos_soldados import perna_minima
from estructo.aplicacoes import enrijecer_no_ponto as en
from estructo.aplicacoes import puxar_ligacao as px
from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from test_enrijecedor_na_inclinada_met36c import com_pilar_alto, marcas
from test_joelho_e_cumeeira_as4h import COLUNA, VIGA, H, V, W, Y, cantos, fazer, portico
from test_ligar_por_cliques_met36 import vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import g, tela  # noqa: F401 — fixtures
from test_solda_choque_enrijecedor_met36b import esperar, no_ponto


# --- a peça de altura variável ----------------------------------------------------------------------------------------
def test_enrijecedor_de_mesa_a_mesa_na_altura_que_a_peca_tem_ali():
    """No meio do pilar de 6 m a altura é (300 + 800)/2 = 550. Entre as mesas, 550 − 25 = 525; numa chapa de 9,5 a face de baixo está 4,75 mm antes, onde
    a peça tem 4,75 × 500/6000 = 0,4 mm a menos: cabem 524. Largura: (200 − 8)/2 = 96."""
    g = portico(COLUNA)  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, g.C1, posicao=3000.0, chanfro=0.0)
    chapas = [c for c in g.e.chapas_metalicas if c.id in x.criadas.values()]
    assert len(chapas) == 2
    for c in chapas:
        q = cantos(c)
        assert (np.ptp(q[:, 0]) * 1000, np.ptp(q[:, 1]) * 1000) == pytest.approx((524.0, 96.0), abs=0.01)
        assert (q[:, 2].min(), q[:, 2].max()) == pytest.approx((3.0 - 0.00475, 3.0 + 0.00475))
        assert 0.0 <= 0.2625 - abs(q[:, 0]).max() < 0.0012 and 0.0 <= 0.2625 - abs(q[:, 0]).min() < 0.0012       # no meio das duas mesas


@pytest.mark.parametrize("s, h", [(1000.0, 300 + 500 / 6), (5000.0, 300 + 2500 / 6)])
def test_a_altura_acompanha_a_posicao(s, h):
    g = portico(COLUNA)  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, g.C1, posicao=s)
    f = px.feito_com(g.e, x, x.parametros)
    assert f.auto["altura"] == math.floor(h - 25 - 4.75 * 500 / 6000) and not f.avisos


def test_encosta_nas_duas_mesas_e_na_alma_e_a_solda_se_verifica():
    """O contorno soldado de cada chapa: a alma e as duas mesas, uma de cada lado da chapa."""
    g = portico(W, VIGA)  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, g.V1, posicao=4000.0, chanfro=0.0)
    [s] = sd.da_ligacao(g.e, x)
    # em s = 4 m, a altura é 800 − 400 × 4/√101; entre as mesas, menos 25; a chapa vai ao milímetro de baixo
    livre = 800 - 400 * 4 / math.hypot(V, 1.0) - 25 - 4.75 * 400 / (1000 * math.hypot(V, 1.0))
    assert max(math.dist(a, b) for a, b in s.linhas) == pytest.approx(math.floor(livre) / 1000, abs=1e-6)      # o cordão da alma corre a altura toda
    curtos = [r for r in s.linhas if math.dist(*r) == pytest.approx(0.096, abs=0.002)]
    assert len(curtos) >= 4                                                                # as duas mesas, nas duas chapas


def test_a_altura_dada_encosta_na_mesa_de_cima_e_a_que_nao_cabe_diz_o_motivo():
    g = portico(COLUNA)  # noqa: F811
    fazer(g, lgm.ENRIJECEDORES, g.C1, posicao=3000.0, altura=200.0)
    with pytest.raises(cm.ComandoRecusado, match="cabem 525 mm"):
        fazer(g, lgm.ENRIJECEDORES, g.C1, posicao=3000.0, altura=600.0)
    with pytest.raises(lgm.LigacaoInvalida, match="zere a inclinação"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.ENRIJECEDORES, pecas=[g.C1.id], parametros={"inclina_altura": 0.2}))


def test_a_chapa_de_no_continua_a_recusar():
    g = portico(COLUNA)  # noqa: F811
    with pytest.raises(lgm.LigacaoInvalida, match="D-3696"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.C1.id, g.V1.id]))


def test_mesa_da_viga_inclinada_na_face_que_tambem_se_inclina():
    """Pilar de 8 m, de 300 a 800: a face da direita está em x = 0,150 + 0,03125 z. A mesa de cima da viga (d − tf)/2 = 150,15 mm acima do eixo, no
    esquadro dela, corre em z = 6 + 0,15015 √1,01 + 0,1 x. As duas retas: z = (6 + 0,15015 √1,01 + 0,015) / (1 − 0,003125)."""
    g = com_pilar_alto(COLUNA)  # noqa: F811
    ms, m = marcas(g, g.C1), 0.15015 * math.sqrt(1.01)
    assert ms["na mesa de cima de V1"] == pytest.approx((H + m + 0.015) / (1 - 0.003125), abs=2e-6)
    assert ms["na mesa de baixo de V1"] == pytest.approx((H - m + 0.015) / (1 - 0.003125), abs=2e-6)


@pytest.mark.parametrize("pilar, face", [(W, 0.155), (COLUNA, None)])
def test_viga_de_altura_variavel_de_esquadro_com_o_pilar(pilar, face):
    """Viga de 4 m, de 800 a 400, em z = 3: cada mesa se inclina 0,05 e, na face do pilar a x, o meio dela está a 0,400 − 0,00625 − 0,05 x do eixo. No pilar de
    300 a 800 em 8 m a face também se inclina: x = 0,150 + 0,03125 z. A conta à mão não separa a espessura no esquadro da mesa e a prumo: 0,008 mm."""
    g = com_pilar_alto(pilar)  # noqa: F811
    vb = bm.BarraMetalica("VB", inicio=(0.0, Y, 3.0), fim=(4.0, Y, 3.0), perfil=VIGA, funcao="Viga")
    g.e.barras_metalicas.append(vb)
    ms = marcas(g, g.C1)
    for nome, sinal in (("cima", 1), ("baixo", -1)):
        if face is not None:
            z = 3 + sinal * (0.39375 - 0.05 * face)
        else:                                                # z = 3 ± (0,39375 − 0,05 (0,150 + 0,03125 z))
            z = (3 + sinal * (0.39375 - 0.0075)) / (1 + sinal * 0.05 * 0.03125)
        assert ms[f"na mesa de {nome} de VB"] == pytest.approx(z, abs=1e-5)


# --- a alça que prende ------------------------------------------------------------------------------------------------
def em(p, valor):
    posicao, marca = p.em(valor, 10.0)
    return posicao, marca.nome


def test_a_alca_prende_na_marca_a_menos_da_folga():
    g = com_pilar_alto()  # noqa: F811
    alvo = 1000 * marcas(g, g.C1)["na mesa de cima de V1"]
    [x] = fazer(g, lgm.ENRIJECEDORES, g.C1, posicao=5000.0)
    a = next(a for a in px.abrir(g.e, x, x.parametros, "EN1A").alcas if a.chave == "posicao")
    p = en.prende_a_alca(g.e, x, a.ponto, a.valor)
    assert p.falta == 0.0 and em(p, alvo - 8.0) == (round(alvo, 1), "na mesa de cima de V1")
    assert p.em(alvo - 12.0, 10.0) is None and em(p, 4003.0) == (4000.0, "no meio")
    assert len(p.marcas()) == 3


def test_nos_repetidos_prende_o_que_esta_na_mao():
    """Três a cada 400 com o terceiro na mão: ele prende no meio, a 4.000, e o primeiro fica a 3.200."""
    g = com_pilar_alto()  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, g.C1, posicao=2500.0, quantidade=3, passo=400.0)
    a = next(a for a in px.abrir(g.e, x, x.parametros, "EN3B").alcas if a.chave == "posicao")
    p = en.prende_a_alca(g.e, x, a.ponto, a.valor)
    assert p.falta == pytest.approx(800.0) and em(p, 3204.0) == (pytest.approx(3200.0), "no meio")


def test_na_altura_variavel_a_alca_corre_no_eixo():
    """Com a mesa de fora reta, o meio da chapa desce em relação a ela; a alça anda no eixo da peça, 1 mm por mm."""
    g = portico(W, VIGA, por_fora=True)  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, g.V1, posicao=4000.0)
    a = next(a for a in px.abrir(g.e, x, x.parametros, "EN1A").alcas if a.chave == "posicao")
    [r] = en.retas(g.e, g.V1.id)
    assert a.direcao == pytest.approx(r.eixo, abs=1e-9) and a.ganho == pytest.approx(1.0, abs=1e-6)
    assert not px.feito_com(g.e, x, x.parametros).avisos and len(sd.da_ligacao(g.e, x)[0].linhas) >= 6


def test_outras_ligacoes_nao_prendem():
    g = com_pilar_alto()  # noqa: F811
    [x] = fazer(g, lgm.EMENDA_TOPO, g.V1, posicao=4000.0)
    assert en.prende_a_alca(g.e, x, (0.0, 0.0, 0.0), 4000.0) is None


def test_puxar_a_alca_na_tela(vista):  # noqa: F811
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    e, v = vista
    v1 = next(q for q in ps.pecas(e).values() if q[1].nome == "V1")[1]
    [r] = en.retas(e, v1.id)
    meio = next(m.s for m in r.marcas if m.nome == "no meio")
    assert v.executor(lgm.lancar(e, [en.enrijecedor(e, v1.id, 1000 * meio - 300.0)]))
    v.recarregar()
    v.usar("selecionar")
    no_ponto(v, tuple(a + (meio - 0.15) * c for a, c in zip(r.inicio, r.eixo)), 700.0)
    v._mostrar_ligacao(e.ligacoes_metalicas[0], escolher=True)
    esperar()
    q = v.quadro
    q.grab()
    c, a = next((c, a) for c, a in q.editor._alcas if a.chave == "posicao")
    for sinal in (QTest.mousePress, QTest.mouseRelease):                                    # apertar e soltar sem andar não muda nada
        sinal(q, Qt.MouseButton.LeftButton, pos=c.toPoint())
    assert e.ligacoes_metalicas[0].parametros["posicao"] == 1000 * meio - 300.0
    d = q.editor.na_tela(tuple(p + 0.297 * k for p, k in zip(a.ponto, a.direcao))) - c       # 3 mm antes do meio: pouco mais de 2 px
    QTest.mousePress(q, Qt.MouseButton.LeftButton, pos=c.toPoint())
    QTest.mouseMove(q, c.toPoint() + QPoint(round(d.x()), round(d.y())))
    esperar()
    assert q.editor.presa.nome == "no meio"
    ditos = []
    q.editor._rotulo = lambda _p, _q, texto: ditos.append(texto)                        # o que a alça na mão diz
    q.grab()
    del q.editor._rotulo
    assert any(t.endswith("mm, no meio") for t in ditos)
    QTest.mouseRelease(q, Qt.MouseButton.LeftButton, pos=c.toPoint() + QPoint(round(d.x()), round(d.y())))
    esperar()
    assert e.ligacoes_metalicas[0].parametros["posicao"] == round(1000 * meio, 1) and q.editor.prende is None and not q.editor.presa


# --- a perna de uma solda só ------------------------------------------------------------------------------------------
def topo(g, **v):  # noqa: F811
    g.C1.fim = (0.0, Y, 8.0)
    a = bm.BarraMetalica("VA", inicio=(0.0, Y, 3.0), fim=(V, Y, 3.0), perfil=W, funcao="Viga")
    g.e.barras_metalicas.append(a)
    [x] = fazer(g, lgm.TOPO, a, g.C1, **v)
    return x


def pernas(g, x):  # noqa: F811
    ids = {i: k for k, i in x.criadas.items()}
    return {(gl.nome_na_ligacao(x, ids.get(s.principal, s.principal)), ids.get(i, i)): s.perna for s in g.e.soldas_metalicas if s.id in x.criadas.values()
            for i in s.secundarias}


def mudar(g, x, solda, valor, **k):  # noqa: F811
    g.h.executar(lgm.lancar(g.e, [lgm.LigacaoMetalica(x.nome, x.tipo, x.pecas, sd.com_perna(g.e, x, x.parametros, solda, valor, **k), dict(x.criadas), id=x.id)]))
    return next(y for y in g.e.ligacoes_metalicas if y.id == x.id)


def test_so_a_solda_clicada_muda_e_as_outras_do_parametro_ficam():
    g = portico()  # noqa: F811
    [x] = fazer(g, lgm.JOELHO, g.C1, g.V1, espessura=16.0, perna=6.0, perna_mesa=8.0)
    antes = pernas(g, x)
    s = next(s for s in sd.da_ligacao(g.e, x) if s.perna == 6.0)
    chave, outras = sd.quem_manda(g.e, x, s)
    assert chave == "perna" and outras >= 1
    dela = set(sd._pares(g.e, x, s))
    y = mudar(g, x, s, 10.0, so_esta=True)
    depois = pernas(g, y)
    assert depois.keys() == antes.keys() and y.parametros["perna"] == 6.0
    assert all(depois[k] == (10.0 if (k[0], gl.nome_na_ligacao(y, k[1])) in dela else antes[k]) for k in antes)


def test_a_propria_nao_segue_as_outras_e_vazio_volta_a_seguir():
    g = portico()  # noqa: F811
    [x] = fazer(g, lgm.JOELHO, g.C1, g.V1, espessura=16.0, perna=6.0)
    s = next(s for s in sd.da_ligacao(g.e, x) if sd.quem_manda(g.e, x, s)[1])
    x = mudar(g, x, s, 10.0, so_esta=True)
    dela = next(q for q in sd.da_ligacao(g.e, x) if q.par == s.par)
    assert dela.perna == 10.0 and sd.tem_propria(g.e, x, x.parametros, dela)
    outra = next(q for q in sd.da_ligacao(g.e, x) if q.perna == 6.0 and q.par != s.par)
    x = mudar(g, x, outra, 7.0)                                                            # as outras juntas
    assert next(q for q in sd.da_ligacao(g.e, x) if q.par == s.par).perna == 10.0 and next(q for q in sd.da_ligacao(g.e, x) if q.par == outra.par).perna == 7.0
    dela = next(q for q in sd.da_ligacao(g.e, x) if q.par == s.par)
    x = mudar(g, x, dela, 12.0)                                                            # a que já é própria muda sozinha sem a caixa
    assert lgm.pernas_proprias(x.parametros) and x.parametros["perna"] == 7.0
    x = mudar(g, x, next(q for q in sd.da_ligacao(g.e, x) if q.par == s.par), None)
    assert not x.parametros[lgm.PROPRIAS] and next(q for q in sd.da_ligacao(g.e, x) if q.par == s.par).perna == 7.0


def test_a_solda_de_varias_pecas_se_divide_e_volta_a_ser_uma():
    """A solda S prende os dois enrijecedores; com a perna própria escrita só para o de um lado, ela vira duas, e a primeira guarda o id."""
    g = portico()  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, g.V1, posicao=4000.0)
    feito = px.feito_com(g.e, x, {**x.parametros, lgm.PROPRIAS: "P1/EN1B = 7,5"})
    assert {k: (s.secundarias, s.perna) for k, s in feito.soldas.items()} == {"S": (["EN1A"], 0.0), "S/EN1B": (["EN1B"], 7.5)}
    assert len({s.id for s in feito.soldas.values()}) == 2
    assert list(px.feito_com(g.e, x, x.parametros).soldas) == ["S"]


def test_a_escrava_leva_a_perna_propria():
    g = portico()  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, g.V1, posicao=4000.0)
    copias = lgi.copias(g.e, x, [g.V2.id], seguir=True)[0]
    g.h.executar(lgm.lancar(g.e, copias))
    [s] = sd.da_ligacao(g.e, x)
    x = mudar(g, x, s, 9.0, so_esta=True)
    y = next(y for y in g.e.ligacoes_metalicas if y.mestre == x.id)
    assert set(pernas(g, x).values()) == set(pernas(g, y).values()) == {9.0} and lgi.igual_a_mestre(y, x)


def test_o_tekla_recebe_a_perna_da_ligacao_e_nao_a_propria():
    """O componente nativo tem uma perna só: vai a mínima, 5 mm com a mesa de 9,7 (NBR 8800, 6.2.6.2.1), e a própria sai no aviso do que ele não recebe."""
    from estructo.tekla import enviar_componentes as ec
    g = portico()  # noqa: F811
    x = topo(g)
    com = {**lgm.conferir(x.tipo, x.parametros), lgm.PROPRIAS: "P1/CH = 12"}
    assert ec._faz_diferenca(g.e, x, com, lgm.PROPRIAS, "")
    s = next(s for s in sd.da_ligacao(g.e, x) if s.par[0] == x.pecas[0])
    x = mudar(g, x, s, 12.0, so_esta=True)
    assert 12.0 in pernas(g, x).values() and ec._perna(g.e, x) == 5.0


def test_abaixo_da_minima_continua_a_se_dizer():
    g = portico()  # noqa: F811
    x = topo(g, espessura=25.0, perna=10.0)
    s = next(s for s in sd.da_ligacao(g.e, x) if sd.quem_manda(g.e, x, s)[0] == "perna")
    x = mudar(g, x, s, 3.0, so_esta=True)
    s = next(q for q in sd.da_ligacao(g.e, x) if q.par == s.par)
    assert s.perna == 3.0 and s.curta and s.minima == perna_minima(g.e, *next((q.principal, q.secundarias) for q in g.e.soldas_metalicas if q.id == s.id))


@pytest.mark.parametrize("texto, motivo", [("CH1 = 8", "não entendi"), ("P1/CH1 = oito", "não entendi"), ("P1/CH1 = 80", "3 a 50")])
def test_texto_errado(texto, motivo):
    with pytest.raises(lgm.LigacaoInvalida, match=motivo):
        lgm.conferir(lgm.TOPO, {lgm.PROPRIAS: texto})


def test_o_campo_so_aparece_com_valor_e_vai_e_volta():
    v = lgm.padroes(lgm.TOPO)
    assert lgm.PROPRIAS not in lgm.valendo(lgm.TOPO, v)
    v[lgm.PROPRIAS] = lgm.texto_das_proprias({("P2", "CH1"): 8.0, ("P1", "CH1"): 6.5})
    assert v[lgm.PROPRIAS] == "P1/CH1 = 6,5; P2/CH1 = 8" and lgm.PROPRIAS in lgm.valendo(lgm.TOPO, v)
    assert lgm.pernas_proprias(v) == {("P1", "CH1"): 6.5, ("P2", "CH1"): 8.0}
    assert lgm.PROPRIAS not in lgm.valendo(lgm.TOPO, {**v, "solda": ps.TOTAL})


def test_a_caixa_so_esta_na_tela(vista):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from estructo_ui.vista_trabalho.alcas import SO_ESTA
    e, v = vista
    v1, c1 = (next(q for q in ps.pecas(e).values() if q[1].nome == n)[1] for n in ("V1", "P2"))
    [x] = gl.candidatas(e, lgm.TOPO, [v1.id, c1.id], {})
    assert v.executor(lgm.lancar(e, [x]))
    v.recarregar()
    v.usar("selecionar")
    x = e.ligacoes_metalicas[0]
    s = next(s for s in sd.da_ligacao(e, x) if sd.quem_manda(e, x, s)[1])
    no_ponto(v, s.linhas[0][0], 900.0)
    v._mostrar_ligacao(x, escolher=True)
    v._escolher_solda(s)
    v.quadro.grab()
    ed = v.quadro.editor
    assert ed.so_esta is False and "vale para mais" in ed.da_solda
    r = next(r for r, chave, _n in ed._botoes if chave == SO_ESTA)
    QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=r.center().toPoint())
    assert ed.so_esta is True and "só nesta solda" in ed.da_solda and not e.ligacoes_metalicas[0].parametros[lgm.PROPRIAS]
    v._mudar_perna(11.0)
    v.quadro.grab()
    x = e.ligacoes_metalicas[0]
    assert set(lgm.pernas_proprias(x.parametros).values()) == {11.0} and "perna própria" in ed.da_solda and ed.so_esta is True
    assert not v.painel_ligacao.campos[lgm.PROPRIAS].isHidden() and not v._valores_a_guardar()[lgm.PROPRIAS]
    campo = v.painel_ligacao.campos[lgm.PROPRIAS]
    certo = campo.text()
    campo.setText("P1/CH = ")                                                               # pela metade: avisa e nada muda
    ed.contagem.emit(SO_ESTA, False)
    assert "não entendi" in v.statusBar().currentMessage() and v.so_esta_solda and e.ligacoes_metalicas[0].parametros[lgm.PROPRIAS] == certo
    campo.setText(certo)
    v._so_esta(False)
    x = e.ligacoes_metalicas[0]
    assert not x.parametros[lgm.PROPRIAS] and ed.so_esta is False and v.painel_ligacao.campos[lgm.PROPRIAS].isHidden()
