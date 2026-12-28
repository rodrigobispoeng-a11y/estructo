"""IU.TM3 (25/12/2026): alças nas pontas, capturas de perpendicular, interseção e direção da peça, e a cota do comprimento digitada."""
import copy
import math

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo.barras_metalicas import BarraMetalica
from estructo_ui.vista_trabalho import quadro as qd
from tests.test_edicao_especial_iu_tm2 import PERFIL, _aplicar, _edificio, _escolher, janela  # noqa: F401

ESQ, SEM = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


# --- o modelo -----------------------------------------------------------------------------------------------------------
def test_comprimento_digitado_anda_a_ponta_pedida_e_guarda_furos():
    e, pav = _edificio()
    v1, antes = pav.vigas[0], copy.deepcopy(e)
    dif = ee.definir_comprimento(e, v1.id, 12.0, do_inicio=True)
    assert e == antes
    _aplicar(e, dif)
    assert v1.pontos == [(-2.0, 0.0), (10.0, 0.0)]
    assert [f.posicao for f in pav.furos_viga] == [4.0, 10.0] and v1.cargas[0].trecho == (3.0, 9.0)      # o mesmo lugar na planta
    _aplicar(e, ee.definir_comprimento(e, v1.id, 11.0))
    assert v1.pontos == [(-2.0, 0.0), (9.0, 0.0)]
    b1 = e.barras_metalicas[0]                                          # (0, 0, 3) a (4, 0, 6): 5 m, direção (0,8; 0; 0,6)
    _aplicar(e, ee.definir_comprimento(e, b1.id, 10.0))
    assert b1.fim == pytest.approx((8.0, 0.0, 9.0)) and b1.inicio == (0.0, 0.0, 3.0)
    for ruim in (0.0, -1.0, math.nan, 10.0):
        with pytest.raises(cm.ComandoRecusado):
            ee.definir_comprimento(e, b1.id, ruim)


def test_mover_a_ponta_da_barra_e_da_viga():
    e, pav = _edificio()
    b1, v1 = e.barras_metalicas[0], pav.vigas[0]
    _aplicar(e, ee.mover_ponta(e, b1.id, 1, (6.0, -2.0, 3.0)))
    assert (b1.inicio, b1.fim) == ((0.0, 0.0, 3.0), (6.0, -2.0, 3.0))
    # a viga desenhada pelo centro, a 10 cm do eixo: vale o deslocamento, e a cota não muda
    _aplicar(e, ee.mover_ponta(e, v1.id, 0, (1.0, 0.1, 3.4), origem=(0.0, 0.1, 2.75)))
    assert v1.pontos == [(1.0, 0.0), (10.0, 0.0)] and [f.posicao for f in pav.furos_viga] == [1.0, 7.0]
    _aplicar(e, ee.mover_ponta(e, v1.id, 1, (10.0, 2.0)))
    assert v1.pontos == [(1.0, 0.0), (10.0, 2.0)]
    with pytest.raises(cm.ComandoRecusado, match="menos de 5 cm"):
        ee.mover_ponta(e, b1.id, 0, b1.fim)


# --- as capturas ----------------------------------------------------------------------------------------------------------
def test_perpendicular_e_direcao_da_peca():
    assert av.pe_da_perpendicular((1.0, 3.0), (0.0, 0.0), (4.0, 0.0)) == (1.0, 0.0)
    assert av.pe_da_perpendicular((5.0, 3.0), (0.0, 0.0), (4.0, 0.0)) is None            # cai fora do trecho
    assert av.pe_da_perpendicular((1.0, 0.0), (0.0, 0.0), (4.0, 0.0)) is None            # já está nele
    assert av.na_direcao((5.004, 0.3), (0.0, 0.0), (4.0, 0.0)) == (5.0, 0.0)             # centímetro inteiro
    assert av.na_direcao((-1.0, 0.0), (0.0, 0.0), (4.0, 0.0)) is None


def test_capturas_da_ponta_no_3d():
    e, _pav = _edificio()
    e.pavimentos[1].vigas = []
    e.barras_metalicas = [BarraMetalica(nome="B1", perfil=PERFIL, inicio=(0.0, 0.0, 3.0), fim=(4.0, 1.0, 3.0)),
                          BarraMetalica(nome="B2", perfil=PERFIL, inicio=(6.0, -2.0, 3.0), fim=(6.0, 3.0, 3.0)),
                          BarraMetalica(nome="B3", perfil=PERFIL, inicio=(5.0, 2.0, 3.0), fim=(8.0, 2.0, 3.0))]
    b1, *_ = e.barras_metalicas
    outras = e3.estrutura(e, com_perfis=False, mostra=lambda p: p.id != b1.id)
    camera = e3.Camera(giro=math.radians(90), altura=math.radians(90), escala=60.0, alvo=(4.0, 0.0, 3.0))

    def em(p, **k):
        return e3.apontar(outras, camera, camera.na_tela(p), b1.fim, fixo=b1.inicio, **k)
    a = em((6.05, 0.05, 3.0))
    assert (a.tipo, a.nome, a.ponto) == ("Perpendicular", "B2", (6.0, 0.0, 3.0))
    a = em((6.0, 2.04, 3.0))
    assert (a.tipo, a.ponto) == ("Interseção", (6.0, 2.0, 3.0)) and set(a.nome.split(" × ")) == {"B2", "B3"}
    a = em((3.0, 0.76, 3.0))
    assert a.tipo == "Direção da peça" and a.ponto[1] == pytest.approx(a.ponto[0] / 4, abs=1e-5)
    assert math.dist(b1.inicio, a.ponto) == pytest.approx(round(math.dist(b1.inicio, a.ponto), 2), abs=1e-5)
    assert em((3.0, 0.76, 3.0), preso=True).tipo in ("Eixo X", "Eixo Y", "Direção da peça")


# --- a planta -------------------------------------------------------------------------------------------------------------
def _digitar(cota, texto, tecla=Qt.Key.Key_Return):
    cota.campo.setText(texto)
    QTest.keyClick(cota.campo, tecla)


def test_cota_da_viga_na_planta(janela, qtbot):  # noqa: F811
    j, _e, pav, planta = janela
    v1, v2 = pav.vigas
    cota = planta.cota_direta
    assert cota.isHidden()
    j.resize(1500, 950)
    j.show()
    qtbot.waitExposed(j)
    planta.enquadrar()
    _escolher(j, v1)
    assert not cota.isHidden() and cota.botao.text() == "1.000,0 cm"
    cota.botao.click()
    assert cota.editando and cota.campo.text() == "1000,0" and cota.ponta == 1
    planta.pre_aquecer(next(p.id for p in _e.pavimentos if p is not pav))      # montar outra planta por trás não fecha o campo
    assert cota.editando and planta._grip_brilhando is planta.grips_vertice[1]
    _digitar(cota, "850", Qt.Key.Key_Escape)
    assert not cota.editando and v1.pontos[-1] == (10.0, 0.0)
    cota.botao.click()
    _digitar(cota, "1200,5")
    assert v1.pontos == [(0.0, 0.0), (12.005, 0.0)] and cota.botao.text() == "1.200,5 cm"
    cota.botao.click()
    cota.trocar.click()
    assert cota.ponta == 0 and planta._grip_brilhando is planta.grips_vertice[0]
    _digitar(cota, "1300,5")
    assert v1.pontos == [(-1.0, 0.0), (12.005, 0.0)]
    j.pilha_desfazer.undo()
    j.pilha_desfazer.undo()
    assert v1.pontos == [(0.0, 0.0), (10.0, 0.0)]
    _escolher(j, v1, v2)
    assert cota.isHidden()                                               # só com uma viga escolhida
    _escolher(j, v2)
    assert cota.botao.text() == "400,0 cm"
    planta.botao_cota.setChecked(False)
    assert cota.isHidden()
    planta.botao_cota.setChecked(True)
    antes = cota.pos()
    planta.zoom_em(QPointF(5, 5), 1.3)
    assert not cota.isHidden() and cota.pos() != antes                   # anda com o desenho
    planta.iniciar_linha()
    planta.mover_cursor(QPointF(80, 80))
    assert cota.isHidden()                                               # não fica na frente dos cliques do comando


def test_grip_da_ponta_na_planta_mostra_o_comprimento_e_guarda_os_furos(janela):  # noqa: F811
    j, _e, pav, planta = janela
    v1 = pav.vigas[0]
    _escolher(j, v1)
    planta._previa_do_grip(v1.id, 1, [(0.0, 0.0), (10.0, 0.0)], (13.0, 0.0))
    assert planta.cota_direta.botao.text() == "1.300,0 cm"
    planta.verticeMovido.emit(v1.id, 0, (-1.0, 0.0))
    assert v1.pontos[0] == (-1.0, 0.0) and [f.posicao for f in pav.furos_viga] == [3.0, 9.0]


# --- nos quadros do aço ---------------------------------------------------------------------------------------------------
def _do_aco(j, qtbot):
    w = j.abrir_nos_e_barras()
    w.resize(1300, 850)
    w.show()
    qtbot.waitExposed(w)
    w.usar(qd.SELECIONAR)
    return w


def _px(p) -> QPoint:
    return QPoint(round(p.x()), round(p.y()))


def _mover(q, onde: QPoint) -> None:
    """O mouse passa por ali sem botão (o `QTest.mouseMove` depende da posição real do cursor na tela)."""
    ev = QMouseEvent(QEvent.Type.MouseMove, QPointF(onde), QPointF(q.mapToGlobal(onde)), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, SEM)
    QApplication.sendEvent(q, ev)


def test_alcas_no_3d_arrastar_clicar_e_digitar(janela, qtbot):  # noqa: F811
    j, e, pav, _planta = janela
    b1, b2 = e.barras_metalicas
    w = _do_aco(j, qtbot)
    q = w.quadro_3d
    q.olhar(90, 90)                                                      # de cima
    w.definir_selecao({b2.id})
    assert q.cota_direta.botao.text() == "4,000 m" and len(q._lugares()) == 2
    q.grab()
    # arrastar a ponta final até o nó no fim da V2, em (9; 4; 3)
    inicio, fim = _px(q._lugares()[1]), _px(q._t((9.0, 4.0, 3.0)))
    QTest.mousePress(q, ESQ, SEM, inicio)
    QTest.mouseMove(q, (inicio + fim) / 2)
    QTest.mouseMove(q, fim)
    assert q.apontado.tipo == "Nó" and q.cota_direta.botao.text() == "6,708 m"           # √(3² + 6²)
    no = q.apontado.ponto
    QTest.mouseRelease(q, ESQ, SEM, fim)
    assert b2.fim == pytest.approx(no) and no[:2] == (9.0, 4.0) and b2.inicio == (6.0, -2.0, 3.0)
    w.recarregar()
    # clicar na alça e digitar
    QTest.mouseClick(q, ESQ, SEM, _px(q._lugares()[0]))
    assert q.alca == 0 and "Shift trava em X, Y ou Z" in w.rotulo_instrucao.text()
    q.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_At, SEM, "@"))
    w.coordenada.insert("0;-1;0")
    w._ponto_digitado()
    assert b2.inicio == (6.0, -3.0, 3.0) and q.alca is None and q.ferramenta == qd.SELECIONAR
    w.recarregar()
    # Esc larga sem mexer; a peça continua escolhida
    QTest.mouseClick(q, ESQ, SEM, _px(q._lugares()[0]))
    w._esc()
    assert q.alca is None and b2.inicio == (6.0, -3.0, 3.0) and w.selecao == {b2.id}
    q.cota_direta.botao.click()
    _digitar(q.cota_direta, "10")
    assert math.dist(b2.inicio, b2.fim) == pytest.approx(10.0) and b2.inicio == (6.0, -3.0, 3.0)
    w.recarregar()
    w.usar(qd.BARRA)
    assert q.direta is None and q.cota_direta.isHidden()                 # lançando, sem alças
    w.usar(qd.SELECIONAR)
    w.definir_selecao({b1.id, b2.id})
    assert q.direta is None


def test_o_desenho_da_estrutura_so_se_refaz_quando_ela_muda(janela, qtbot, monkeypatch):  # noqa: F811
    j, e, _pav, _planta = janela
    w = _do_aco(j, qtbot)
    q, vezes = w.quadro_3d, []
    w.definir_selecao({e.barras_metalicas[1].id})
    q.grab()
    original = type(q)._pintar_fundo
    monkeypatch.setattr(type(q), "_pintar_fundo", lambda self, *a: vezes.append(1) or original(self, *a))
    q.pegar_alca(1)
    for k in range(5):
        q.apontar(QPointF(100 + 20 * k, 200))
        q.grab()
    assert not vezes
    for muda in (lambda: q.largar_alca() and w.definir_selecao(()), lambda: q.olhar(30, 40), lambda: w.caixa_nomes.setChecked(False), w.recarregar):
        vezes.clear()
        muda()
        q.grab()
        assert vezes


def test_alcas_na_vista_plana(janela, qtbot):  # noqa: F811
    j, e, _pav, _planta = janela
    b2 = e.barras_metalicas[1]
    w = _do_aco(j, qtbot)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Tipo"))
    w.usar(qd.SELECIONAR)
    q = w.quadro_plano
    w.definir_selecao({b2.id})
    q.grab()
    assert len(q._lugares()) == 2 and q.cota_direta.botao.text() == "4,000 m"
    QTest.mouseClick(q, ESQ, SEM, _px(q._lugares()[1]))
    assert q.alca == 1
    _mover(q, _px(q._ponto_na_tela((6.0, 3.0, 3.0))))
    assert q.captura.tipo == "Direção da peça"
    QTest.mouseClick(q, ESQ, SEM, _px(q._ponto_na_tela((6.0, 3.0, 3.0))))
    assert b2.fim[0] == pytest.approx(6.0) and b2.fim[1] == pytest.approx(3.0, abs=0.02) and b2.fim[1] == round(b2.fim[1], 2)
    w.recarregar()
    QTest.mouseClick(q, ESQ, SEM, _px(q._lugares()[1]))
    w.coordenada.setText("7;1")
    w._ponto_digitado()
    assert b2.fim == pytest.approx((7.0, 1.0, 3.0))
