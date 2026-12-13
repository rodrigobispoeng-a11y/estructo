"""Coleta de lixo do Python só na linha da interface (estabilidade, pedido do Eng. Rodrigo de 28/11/2026).

«Melhoria na estabilidade contra fechamentos inesperados». O coletor de ciclos do Python roda na linha que estiver
alocando quando o contador da geração 0 passa do limiar. Se for a linha de um cálculo (processamento global, «Refazer
pelo cálculo», alojamento do pilar, editor de lajes), ele destrói ali os objetos do Qt já soltos que estavam presos
num ciclo (janelas fechadas, figuras, timers com `lambda`), e o Qt só aceita destruir um QObject na linha dele: o
programa cai sem mensagem (violação de acesso em `pyside6.abi3.dll`, 10 quedas no mesmo endereço no registro de
aplicativos do Windows do Predator entre 23 e 27/11/2026; a mesma queda foi achada nos testes do editor em 27/11).

Remédio usual em programas PySide/PyQt com linhas de execução: desligar a coleta automática e fazê-la pela própria
linha da interface, num temporizador, com os mesmos limiares do Python (só coleta a geração cujo contador passou do
limiar, como o coletor automático faria). Assim nenhum ciclo é desfeito fora da linha da interface, em nenhuma linha
de execução, inclusive nas que ainda vierem.

- `instalar(app)`: no `app.py`, antes da janela principal; uma vez por processo.
- `coletar_se_preciso()`: a coleta da linha da interface (o temporizador chama; os testes chamam ao fim de cada teste).
- `sem_coleta_automatica()`: para quem roda cálculo numa linha própria quando o `instalar` não foi chamado (testes):
  coleta antes, deixa a automática parada durante o bloco e religa depois, sempre na linha da interface.
"""
from __future__ import annotations

import gc
import threading
from contextlib import contextmanager

from PySide6.QtCore import QObject, QTimer

INTERVALO_MS = 1000          # o contador da geração 0 sobe rápido, mas um ciclo esperar um segundo não pesa
# M2b (12/12/2026, OBRA-7): com o temporizador, a coleta de um desenho grande (a 1ª visita de um pavimento cria centenas
# de milhares de objetos) cai inteira logo depois do comando: 0,5 a 0,9 s parados na 05-GARAGEM, com o mouse andando.
# Com o mouse em movimento ou um botão apertado, a coleta espera a mão parar, até estes limites (memória e tempo)
ADIAR_ATE_OBJETOS = 1_500_000    # objetos novos ainda não coletados (contador da geração 0)
ADIAR_ATE_S = 20.0


def coletar_se_preciso() -> int:
    """Coleta, NESTA linha, a geração mais velha cujo contador passou do limiar (como o automático faria). Devolve a
    geração coletada ou −1. Fora da linha principal não faz nada (é justamente o que se quer evitar)."""
    if threading.current_thread() is not threading.main_thread():
        return -1
    limiares = gc.get_threshold()
    contagem = gc.get_count()
    geracao = -1
    for g in range(min(len(limiares), len(contagem))):
        if limiares[g] and contagem[g] > limiares[g]:
            geracao = g
    if geracao >= 0:
        gc.collect(geracao)
    return geracao


def _mao_no_mouse(estado: dict) -> bool:
    """O mouse andou desde a última volta do temporizador, ou há um botão apertado (sem filtro de eventos na aplicação:
    ele passaria cada evento do Qt pelo Python)."""
    from PySide6.QtGui import QCursor
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    posicao = QCursor.pos()
    andou = posicao != estado.get("cursor")
    estado["cursor"] = posicao
    return andou or QApplication.mouseButtons() != Qt.MouseButton.NoButton


def adiar_coleta(estado: dict, agora: float, mao_no_mouse: bool) -> bool:
    """True: a coleta desta volta espera (o usuário está mexendo e os limites de memória e de tempo não passaram)."""
    if not mao_no_mouse:
        estado.pop("adiada_desde", None)
        return False
    desde = estado.setdefault("adiada_desde", agora)
    if gc.get_count()[0] > ADIAR_ATE_OBJETOS or agora - desde > ADIAR_ATE_S:
        estado.pop("adiada_desde", None)
        return False
    return True


class _Coletor(QObject):
    def __init__(self, pai: QObject, intervalo_ms: int) -> None:
        super().__init__(pai)
        self.setObjectName("coletorDeLixo")
        self.estado: dict = {}
        self.temporizador = QTimer(self)
        self.temporizador.setInterval(intervalo_ms)
        self.temporizador.timeout.connect(self._volta)
        self.temporizador.start()

    def _volta(self) -> None:
        import time
        if adiar_coleta(self.estado, time.monotonic(), _mao_no_mouse(self.estado)):
            return
        coletar_se_preciso()


_instalado: _Coletor | None = None


def instalar(app: QObject, intervalo_ms: int = INTERVALO_MS) -> QObject:
    """Desliga a coleta automática e passa a coletar pela linha da interface a cada `intervalo_ms`. Idempotente."""
    global _instalado
    if _instalado is None:
        gc.collect()
        # o que já foi carregado (módulos, classes, tabelas) vive até o fim: sai das coletas completas, que ficam
        # mais curtas (edifício-modelo aberto: 118 ms por coleta completa na nuvem, 28/11/2026)
        gc.freeze()
        gc.disable()
        _instalado = _Coletor(app, intervalo_ms)
    return _instalado


def instalado() -> bool:
    return _instalado is not None


@contextmanager
def sem_coleta_automatica():
    """Bloco em que uma linha secundária calcula: a coleta automática fica parada (se estava ligada) e volta depois.
    Chamar da linha da interface. Com o `instalar` ativo não muda nada (a automática já está desligada)."""
    ligada = gc.isenabled()
    if ligada:
        gc.collect()
        gc.disable()
    try:
        yield
    finally:
        if ligada:
            gc.enable()
