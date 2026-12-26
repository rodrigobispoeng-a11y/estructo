"""MET.36c: o enrijecedor prende também nas mesas da viga inclinada que chega, e a posição dele se digita na cota do desenho.

Contas à mão no pórtico da AS.4h: pilar em x = 0, viga a subir 1 m em 10 m desde (0; 6), as duas em W 310 × 38,7 (d 310, tw 5,8, tf 9,7 mm)."""
import math

import pytest

from estructo.aplicacoes import enrijecer_no_ponto as en
from estructo.aplicacoes import puxar_ligacao as px
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from test_joelho_e_cumeeira_as4h import VIGA, G, H, S, V, W, Y, cantos, chapa, fazer, portico
from test_ligar_por_cliques_met36 import vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import g, tela  # noqa: F401 — fixtures
from test_solda_choque_enrijecedor_met36b import esperar, no_ponto

FACE = 0.310 / 2


def com_pilar_alto(*perfis):
    g = portico(*perfis)  # noqa: F811
    g.C1.fim = (0.0, Y, 8.0)
    return g


def marcas(g, peca):  # noqa: F811
    [r] = en.retas(g.e, peca.id)
    return {m.nome: m.s for m in r.marcas}


# --- onde prende ------------------------------------------------------------------------------------------------------
def test_mesas_da_viga_inclinada_na_face_do_pilar():
    """Na face do pilar, x = 0,155, o eixo da viga já subiu 0,1 × 0,155; as mesas ficam a (d − tf)/2 no esquadro dela, ou × √1,01 a prumo."""
    g = com_pilar_alto()  # noqa: F811
    meio, meia = H + 0.1 * FACE, (0.310 - 0.0097) / 2 * G
    ms = marcas(g, g.C1)
    assert ms["na mesa de cima de V1"] == pytest.approx(meio + meia, abs=1e-6)
    assert ms["na mesa de baixo de V1"] == pytest.approx(meio - meia, abs=1e-6)


@pytest.mark.parametrize("viga", [W, VIGA])
def test_com_a_chapa_de_topo_da_a_altura_dos_enrijecedores_do_joelho(viga):
    """A macro do joelho, conferida à mão na AS.4h, põe os enrijecedores no meio das mesas onde elas tocam a chapa; na viga de altura variável as duas mesas
    têm inclinação própria."""
    g = com_pilar_alto(W, viga)  # noqa: F811
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, espessura=16.0)
    da_macro = sorted({round(float(cantos(chapa(g, x, k))[:, 2].mean()), 5) for k in x.criadas if k.startswith("EN")})
    assert sorted(s for n, s in marcas(g, g.C1).items() if "V1" in n) == pytest.approx(da_macro, abs=2e-5)


def test_na_viga_as_mesas_do_pilar_nao_sao_de_cima_nem_de_baixo():
    """A mesa de dentro do pilar, com o centro em x = 0,15015, sobe até a face de baixo da viga: ao longo dela, 0,15015 × √1,01 mais 0,1 × 0,155."""
    g = portico()  # noqa: F811
    s = marcas(g, g.V1)["na mesa de C1"]
    assert s == pytest.approx((FACE - 0.00485) * G - 0.1 * FACE, abs=1e-6)


def test_viga_torta_em_planta_na_alma_da_que_recebe():
    """A 45° em planta, saindo do eixo da V1 em (4; 50): a alma dela encontra a face da alma da V1, a 2,9 mm do eixo, 2,9 mm adiante."""
    g = portico()  # noqa: F811
    a, b = (bm.BarraMetalica(n, inicio=i, fim=f, perfil=W, funcao="Viga") for n, i, f in
            (("VA", (0.0, Y, 3.0), (8.0, Y, 3.0)), ("VB", (4.0, Y, 3.0), (7.0, Y + 3.0, 3.0))))
    g.e.barras_metalicas += [a, b]
    assert marcas(g, a)["na alma de VB"] == pytest.approx(4.0029, abs=1e-6)


def test_quem_corre_ao_longo_nao_prende():
    """A menos de 30° da peça, a mesa da outra não chega a ponto nenhum."""
    g = portico()  # noqa: F811
    a, b = (bm.BarraMetalica(n, inicio=i, fim=f, perfil=W, funcao="Viga") for n, i, f in
            (("VA", (0.0, Y, 3.0), (8.0, Y, 3.0)), ("VB", (4.0, Y, 3.0), (8.0, Y, 5.0))))
    g.e.barras_metalicas += [a, b]
    assert math.degrees(math.atan(2 / 4)) < 30 and not any("VB" in n for n in marcas(g, a))


# --- a cota -----------------------------------------------------------------------------------------------------------
def aberta(g, peca, **valores):  # noqa: F811
    [x] = fazer(g, lgm.ENRIJECEDORES, peca, **valores)
    return x, px.abrir(g.e, x, x.parametros, "EN1A")


def cotas(ed):
    return {m.chave: m for m in ed.medidas if m.chave in ("posicao", "passo", px.DO_FIM)}


def test_cotas_ao_comeco_e_ao_fim():
    """No pilar de 8 m, a 5,5 m do pé sobram 2,5 m; a cota corre junto da mesa, a 155 mm do eixo."""
    g = com_pilar_alto()  # noqa: F811
    x, ed = aberta(g, g.C1, posicao=5500.0)
    a, b = cotas(ed)["posicao"], cotas(ed)[px.DO_FIM]
    assert (a.valor, b.valor) == pytest.approx((5500.0, 2500.0), abs=1e-6) and "passo" not in cotas(ed)
    assert (a.a[2], a.b[2], b.a[2], b.b[2]) == pytest.approx((0.0, 5.5, 5.5, 8.0), abs=1e-9) and abs(a.a[0]) == pytest.approx(FACE, abs=1e-6)
    assert px.mudar(g.e, x, ed, "posicao", 5864.5, a).parametros["posicao"] == 5864.5
    assert px.mudar(g.e, x, ed, px.DO_FIM, 1000.0, b).parametros["posicao"] == pytest.approx(7000.0)
    with pytest.raises(lgm.LigacaoInvalida, match="8000 mm"):
        px.mudar(g.e, x, ed, px.DO_FIM, 9000.0, b)
    with pytest.raises(lgm.LigacaoInvalida, match="fora da peça"):
        px.mudar(g.e, x, ed, "posicao", 9000.0, a)


def test_repetidos_medem_se_do_primeiro_e_do_ultimo():
    """Três a cada 400 mm no meio dos 8 m: 3.600, 4.000 e 4.400; do último ao fim, 3.600. Com 1.000 até o fim, o primeiro vai a 8.000 − 1.000 − 800."""
    g = com_pilar_alto()  # noqa: F811
    x, ed = aberta(g, g.C1, quantidade=3, passo=400.0)
    m = cotas(ed)
    assert (m["posicao"].valor, m["passo"].valor, m[px.DO_FIM].valor) == pytest.approx((3600.0, 400.0, 3600.0))
    assert sorted({round(float(cantos(c)[:, 2].mean()), 4) for c in ed.feito.chapas.values()}) == [3.6, 4.0, 4.4]
    nova = px.mudar(g.e, x, ed, px.DO_FIM, 1000.0, m[px.DO_FIM])
    assert nova.parametros["posicao"] == pytest.approx(6200.0)
    assert max(float(cantos(c)[:, 2].mean()) for c in nova.feito.chapas.values()) == pytest.approx(7.0)
    assert px.mudar(g.e, x, ed, "passo", 500.0, m["passo"]).parametros["passo"] == 500.0


def test_a_emenda_numa_peca_so_tem_a_mesma_cota():
    g = com_pilar_alto()  # noqa: F811
    [x] = fazer(g, lgm.EMENDA_TOPO, g.V1, posicao=4000.0)
    ed = px.abrir(g.e, x, x.parametros, next(k for k in x.criadas if k.startswith("CH")))
    m, L = cotas(ed), 1000 * math.hypot(V, S)
    assert (m["posicao"].valor, m[px.DO_FIM].valor) == pytest.approx((4000.0, L - 4000.0), abs=0.01)


def test_digitar_a_posicao_no_desenho(vista):  # noqa: F811
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtTest import QTest
    e, v = vista
    v1 = next(q for q in ps.pecas(e).values() if q[1].nome == "V1")[1]
    [r] = en.retas(e, v1.id)
    assert v.executor(lgm.lancar(e, [en.enrijecedor(e, v1.id, 1500.0)]))
    v.recarregar()
    v.usar("selecionar")
    no_ponto(v, tuple(a + 1.5 * c for a, c in zip(r.inicio, r.eixo)), 900.0)             # de perto: nenhuma das duas pontas aparece
    v._mostrar_ligacao(e.ligacoes_metalicas[0], escolher=True)
    esperar()
    v.quadro.grab()
    editor, tudo = v.quadro.editor, QRectF(v.quadro.rect())
    na_tela = {m.chave: (c, m) for c, m in editor._cotas}
    assert {"posicao", px.DO_FIM} <= set(na_tela) and all(tudo.contains(na_tela[k][0].center()) for k in ("posicao", px.DO_FIM))
    QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=na_tela["posicao"][0].center().toPoint())
    assert editor.campo.isVisible() and editor.campo.text() == "1500"
    QTest.keyClick(editor.campo, Qt.Key.Key_Return)                                       # sem mudar, nada muda
    assert e.ligacoes_metalicas[0].parametros["posicao"] == 1500.0
    v._cota_digitada(na_tela["posicao"][1], "1.500")                                     # o ponto podia ser vírgula: pede outra vez
    assert e.ligacoes_metalicas[0].parametros["posicao"] == 1500.0
    editor.abrir_campo(na_tela["posicao"][1], na_tela["posicao"][0])
    editor.campo.setText("1725,5")
    QTest.keyClick(editor.campo, Qt.Key.Key_Return)
    assert e.ligacoes_metalicas[0].parametros["posicao"] == 1725.5 and v.painel_ligacao.valores()["posicao"] == 1725.5
    v._cota_digitada(next(m for m in editor.edicao.medidas if m.chave == px.DO_FIM), "2000")
    assert e.ligacoes_metalicas[0].parametros["posicao"] == pytest.approx(1000 * r.comprimento - 2000.0, abs=0.1)
