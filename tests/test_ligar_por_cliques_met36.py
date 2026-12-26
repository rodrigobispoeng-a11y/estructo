"""MET.36: criar a ligação clicando nas peças em ordem e apertando Enter, como no Advance Steel. Galpão das macros da MET.28: V1 e V2 de 12 m entre
pilares, V3 apoiada na V1, D1 diagonal e VC1 viga de cobertura inclinada."""
import pytest

from estructo.aplicacoes import ligar_pecas as lp
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from test_macros_de_ligacao_met28 import fazer, g, tela  # noqa: F401 — fixtures


# --- sem tela ---------------------------------------------------------------------------------------------------------
def test_cada_par_de_pecas_ganha_a_ligacao_usual(g):  # noqa: F811
    assert lp.servem(g.e, [g.p1.id]) == [lgm.BASE]
    assert lp.servem(g.e, [g.v1.id]) == []                                            # a viga sozinha espera a segunda peça
    assert lp.servem(g.e, [g.p1.id, g.v1.id])[0] == lgm.TOPO                          # viga no pilar
    assert lp.servem(g.e, [g.v1.id, g.v3.id])[0] == lgm.SIMPLES                       # viga na viga
    assert lp.servem(g.e, [g.v1.id, g.p1.id]) == lp.servem(g.e, [g.p1.id, g.v1.id])
    assert lp.servem(g.e, [g.p1.id, g.d1.id])[0] == lgm.NO                            # cantoneira do contraventamento no pilar


def test_vigas_alinhadas_se_emendam(g):  # noqa: F811
    a = bm.BarraMetalica("B1", inicio=(20.0, 0.0, 3.0), fim=(23.0, 0.0, 3.0), perfil="W 310 × 38,7")
    b = bm.BarraMetalica("B2", inicio=(23.0, 0.0, 3.0), fim=(26.0, 0.0, 3.0), perfil="W 310 × 38,7")
    g.e.barras_metalicas += [a, b]
    assert lp.servem(g.e, [a.id, b.id])[0] == lgm.TALAS and lgm.EMENDA_TOPO in lp.servem(g.e, [a.id, b.id])


def test_no_canto_a_primeira_clicada_recebe(g):  # noqa: F811
    """Duas vigas que se encontram pelas pontas: cada uma serve de apoio à outra, e saía uma ligação em cada sentido."""
    a = bm.BarraMetalica("B1", inicio=(20.0, 0.0, 3.0), fim=(23.0, 0.0, 3.0), perfil="W 310 × 38,7")
    b = bm.BarraMetalica("B2", inicio=(23.0, 0.0, 3.0), fim=(23.0, 4.0, 3.0), perfil="W 310 × 38,7")
    g.e.barras_metalicas += [a, b]
    assert [x.pecas for x in lp.candidatas(g.e, lgm.SIMPLES, [a.id, b.id])] == [[b.id, a.id]]
    [x] = lp.candidatas(g.e, lgm.SIMPLES, [b.id, a.id])
    assert x.pecas == [a.id, b.id] and x.nome == "CA1"


def test_diz_por_que_nao_liga(g):  # noqa: F811
    fazer(g, lgm.TOPO, g.v1, g.p1)
    assert "P1 e V1 já estão ligadas por CT1" in lp.porque_nao(g.e, lgm.TOPO, [g.p1.id, g.v1.id])
    assert lp.porque_nao(g.e, lgm.SIMPLES, [g.v2.id, g.d1.id]) == "nenhuma ponta de V2 e D1 chega à outra peça"
    assert lp.porque_nao(g.e, lgm.TOPO, [g.p1.id, g.p2.id]) == "dois pilares não formam esta ligação"


@pytest.mark.parametrize("tipo", ["", *lgm.TIPOS])
def test_todo_tipo_tem_os_passos(tipo):
    assert lp.passo(tipo, 0) and lp.passo(tipo, 9) == ""


# --- na tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def vista(tela):  # noqa: F811
    from PySide6.QtCore import Qt
    _j, e, v = tela
    v.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
    v.resize(1500, 900)
    v.abrir_3d()
    q = v.quadro_3d
    q.resize(900, 600)
    q.olhar(235, 20)
    q.grab()
    q._ajustar = False
    q.camera.alvo, q.camera.escala = (0.6, 0.0, 3.4), 250.0
    v.definir_selecao(())
    return e, v


def clicar(v, ponto):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=v.quadro._t(ponto).toPoint())


def enter(v, onde=None):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.keyClick(onde or v.quadro, Qt.Key.Key_Return)


def test_viga_na_viga_clica_nas_duas_e_enter(vista):
    from estructo_ui.vista_trabalho.ligar import LIGAR
    e, v = vista
    v1, v3 = e.pavimentos[1].vigas[0], e.pavimentos[1].vigas[2]
    v.quadro.camera.alvo = (3.0, 0.5, 3.8)
    cota = next(q.peca.a[2] for q in v.quadro.conteudo.pecas if q.peca.id == v1.id)
    v.usar(LIGAR)
    assert "Clique na primeira peça" in v.rotulo_instrucao.text() and v.painel_ligacao.tipos.isHidden()
    enter(v)                                                                          # com peça faltando, só diz o que falta
    assert not e.ligacoes_metalicas and "primeira peça" in v.statusBar().currentMessage()
    clicar(v, (2.2, 0.0, cota))
    assert v.ordem == [v1.id] and "V1 é a 1ª. Clique na segunda peça" in v.rotulo_instrucao.text()
    assert v.quadro.ordem[0][1] == pytest.approx((2.2, 0.0, cota), abs=0.01)          # o número fica onde se clicou
    enter(v)
    assert not e.ligacoes_metalicas                                                   # como no Advance Steel, o Enter entre as peças não atrapalha
    clicar(v, (3.0, 1.0, cota))
    assert v.ordem == [v1.id, v3.id] and "V3 chega em V1: chapa simples na alma. Enter cria." in v.rotulo_instrucao.text()
    enter(v)
    [x] = e.ligacoes_metalicas
    assert x.tipo == lgm.SIMPLES and x.pecas == [v3.id, v1.id] and v.ligacao.id == x.id
    assert v.quadro.editor.edicao is not None                                         # criada, já se puxa
    enter(v)                                                                          # Enter repete a ferramenta
    assert v.ligando and v.acoes[LIGAR].isChecked() and v.ordem == []


@pytest.mark.parametrize("em_3d", [False, True])
def test_macro_de_um_tipo_segue_os_mesmos_passos(vista, em_3d):
    e, v = vista
    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    if not em_3d:
        v.abrir_vista(v.vista)
    v.usar(lgm.TOPO)
    assert "o pilar ou a viga de apoio" in v.rotulo_instrucao.text()
    v._peca_clicada(p1.id, False)
    assert "Clique na viga que chega" in v.rotulo_instrucao.text()
    v._peca_clicada(v1.id, False)
    assert "V1 chega em P1: chapa de topo. Enter cria." in v.rotulo_instrucao.text()
    enter(v)
    assert [x.tipo for x in e.ligacoes_metalicas] == [lgm.TOPO]


def test_tipo_trocado_no_painel_vale_para_as_proximas(vista):
    from estructo_ui.vista_trabalho.ligar import LIGAR
    e, v = vista
    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    v.usar(LIGAR)
    v._peca_clicada(p1.id, False)
    assert v.tipo_da_ligacao == lgm.BASE                                              # o pilar sozinho já serve à placa de base
    v._peca_clicada(v1.id, False)
    painel = v.painel_ligacao
    assert v.tipo_da_ligacao == lgm.TOPO and not painel.tipos.isHidden()
    painel.tipoEscolhido.emit(lgm.SIMPLES)
    assert v.tipo_da_ligacao == lgm.SIMPLES and "chapa simples" in v.rotulo_instrucao.text()
    enter(v)
    v.usar(LIGAR)
    outro = next(p for p in e.pilares if p.id != p1.id and lp.servem(e, [p.id, v1.id]))
    v._peca_clicada(outro.id, False)
    v._peca_clicada(v1.id, False)
    assert v.tipo_da_ligacao == lgm.SIMPLES


def test_enter_no_campo_do_painel_cria_e_o_da_coordenada_nao(vista):
    e, v = vista
    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    v.show()
    v.usar(lgm.TOPO)
    v._peca_clicada(p1.id, False)
    v._peca_clicada(v1.id, False)
    v.activateWindow()
    v.coordenada.setFocus()
    assert v.coordenada.hasFocus()
    enter(v, v.coordenada)
    assert not e.ligacoes_metalicas
    campo = v.painel_ligacao.campos["espessura"].editor
    campo.setFocus()
    campo.selectAll()
    from PySide6.QtTest import QTest
    QTest.keyClicks(campo, "25")
    enter(v, campo)
    assert [x.parametros["espessura"] for x in e.ligacoes_metalicas] == [25.0]


def test_o_botao_do_ribbon_abre_ligar_pecas(tela):  # noqa: F811
    from estructo_ui.vista_trabalho.ligar import LIGAR
    j, _e, v = tela
    j.registro.executar("metalica.ligacoes")
    assert v.ligando and v.acoes[LIGAR].isChecked()


def test_janela_do_3d_ainda_pega_varias(vista):
    e, v = vista
    mez = e.pavimentos[1]
    v.usar(lgm.TOPO)
    v._janela_escolheu([mez.vigas[0].id, *(p.id for p in e.pilares)], [], False)
    assert len(v.novas) >= 2 and "ligações do tipo chapa de topo" in v.rotulo_instrucao.text()
    enter(v)
    assert len(e.ligacoes_metalicas) == len(v.novas)
