"""CN.1 (16/12/2026): «ao clicar em Cancelar no editor de armaduras, ou em alguma calculadora, às vezes o programa trava e
não fecha» (Eng. Rodrigo; depois: «verifique o botão Cancelar de forma geral, onde ele existir»).

Causa achada no registro do notebook (travamentos de 12/12 e 14/12 com o editor de armaduras aberto, e o fechamento da
janela principal rodando dentro do laço de espera do cálculo em 15/12): enquanto um cálculo roda em segundo plano
(`em_segundo_plano.executar`, ex.: o editor refazendo o detalhe depois de apagar um ferro), o X da janela chegava como
fechamento do sistema, passava pelo filtro da entrada e rodava o Cancelar dentro do laço de espera. O Cancelar perguntava
«Descartar as mudanças?»; a pergunta ficava sob a janela de andamento, sem aceitar clique (a entrada estava barrada), e o
laço de espera não voltava nunca mais, porque só volta depois que a pergunta for respondida.

Oráculos (comportamento, sem número a calibrar):
1. Uma pergunta aberta durante o cálculo é respondida com um clique depois que o cálculo termina, e o cálculo devolve o
   resultado: antes da correção o clique não chegava e só a válvula do teste (5 s) a fechava.
2. O fechamento vindo do sistema (X, Alt+F4) é barrado durante o cálculo, como os cliques; o fechamento pedido pelo
   próprio programa passa.
3. A vigia grava o travamento que ainda dura (uma vez) além de gravar o fim, para o travamento que nunca volta.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QMessageBox

from estructo_ui import vigia_travamento as vt
from estructo_ui.janelas import em_segundo_plano
from estructo_ui.janelas.em_segundo_plano import _SemEntrada


def _perguntas(janela) -> list[QMessageBox]:
    return [c for c in janela.findChildren(QMessageBox) if c.isVisible()]


def test_pergunta_aberta_no_meio_do_calculo_tem_resposta(qtbot):
    editor = QDialog()
    qtbot.addWidget(editor)
    editor.show()
    estado = {"resposta": None, "valvula": False, "andamento_visivel": None}

    def cancelar_do_editor():                 # o reject() do editor com mudança feita (a pergunta de verdade: o
        caixa = QMessageBox(QMessageBox.Icon.Question, "Descartar",            # conftest troca o QMessageBox.question)
                            "Descartar as mudanças feitas no detalhe?",
                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, editor)
        estado["resposta"] = caixa.exec()

    def clicar_sim():
        andamento = editor.findChild(QDialog, "andamentoSegundoPlano")
        estado["andamento_visivel"] = bool(andamento is not None and andamento.isVisible())
        for caixa in _perguntas(editor):
            QTest.mouseClick(caixa.button(QMessageBox.StandardButton.Yes), Qt.MouseButton.LeftButton)

    def valvula():                            # só para o teste não ficar preso sem a correção
        for caixa in _perguntas(editor):
            estado["valvula"] = True
            caixa.done(QMessageBox.StandardButton.No)

    QTimer.singleShot(100, editor, cancelar_do_editor)       # a pergunta abre com o cálculo rodando
    QTimer.singleShot(1500, editor, clicar_sim)              # o cálculo (0,6 s) já acabou
    QTimer.singleShot(5000, editor, valvula)
    inicio = time.monotonic()
    resultado = em_segundo_plano.executar(lambda: time.sleep(0.6) or 42, "Refazendo o detalhe…", editor)
    assert resultado == 42
    assert not estado["valvula"], "a pergunta aberta durante o cálculo não aceitou o clique (programa parado)"
    assert estado["resposta"] == QMessageBox.StandardButton.Yes.value
    assert estado["andamento_visivel"] is False      # a janela de andamento saiu de cima da pergunta
    assert time.monotonic() - inicio < 4.0
    assert em_segundo_plano.em_curso == 0


class _FecharDoSistema:
    """O fechamento que o Windows manda pelo X ou pelo Alt+F4 (o Qt o marca como espontâneo)."""

    def __init__(self) -> None:
        self.ignorado = False

    def type(self):
        return QEvent.Type.Close

    def spontaneous(self) -> bool:
        return True

    def ignore(self) -> None:
        self.ignorado = True


def test_fechar_pelo_x_fica_barrado_durante_o_calculo(qtbot):
    filtro = _SemEntrada()
    janela = QDialog()
    qtbot.addWidget(janela)
    do_sistema = _FecharDoSistema()
    assert filtro.eventFilter(janela, do_sistema) is True
    assert do_sistema.ignorado and filtro.fechar_barrados == 1
    do_programa = QCloseEvent()                       # close() no código: não espontâneo
    assert filtro.eventFilter(janela, do_programa) is False
    assert filtro.fechar_barrados == 1


def test_filtro_sai_e_janela_fecha_normal_depois_do_calculo(qtbot):
    janela = QDialog()
    qtbot.addWidget(janela)
    janela.show()
    em_segundo_plano.executar(lambda: time.sleep(0.05), "x", janela)
    janela.reject()                                   # o Cancelar depois do cálculo fecha na hora
    assert not janela.isVisible()


def _comando_lento(segundos: float) -> None:
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        sum(range(1000))


def test_vigia_grava_o_travamento_ainda_em_curso(qtbot):
    gravados = []
    vigia = vt.VigiaTravamento(lambda titulo, texto: gravados.append(titulo), limite=0.3)
    vigia.provisorio = 0.8
    vigia.iniciar()
    try:
        qtbot.wait(300)
        _comando_lento(1.6)
        assert len(vigia.provisorios) == 1           # gravado ANTES de a interface voltar
        assert gravados == ["Interface travada (ainda parada)"]
        qtbot.waitUntil(lambda: len(vigia.travamentos) == 1, timeout=3000)
    finally:
        vigia.parar()
    assert gravados == ["Interface travada (ainda parada)", "Interface travada"]
    assert vigia.provisorios[0].duracao < vigia.travamentos[0].duracao
    assert "_comando_lento" in vigia.provisorios[0].funcoes


def test_andamento_na_linha_da_interface_barra_o_x_ate_o_fim(qtbot):
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.andamento_passos import andamento
    janela = QDialog()
    qtbot.addWidget(janela)
    with andamento(janela, "Gerar detalhamento", total=2) as a:
        a.avisar(0, 2, "primeiro passo")
        filtro = a.sem_fechar
        assert filtro is not None
        do_sistema = _FecharDoSistema()
        assert QApplication.instance() is not None and filtro.eventFilter(janela, do_sistema) is True
        assert do_sistema.ignorado
    assert a.sem_fechar is None                      # saiu da aplicação com o fim do trabalho


def test_soltar_a_placa_de_cena_ja_destruida_nao_levanta(qtbot):
    """Registro do notebook: 14× «Internal C++ object (CenaPlanta) already deleted» em `_desligar_vistas` ao fechar."""
    import shiboken6
    from PySide6.QtWidgets import QGraphicsScene

    from estructo_ui.desenho2d.placa import CenaNaPlaca
    cena = QGraphicsScene()
    placa = CenaNaPlaca(cena)
    shiboken6.delete(cena)
    placa.soltar()                                    # antes: RuntimeError
    assert placa.itens == {}
