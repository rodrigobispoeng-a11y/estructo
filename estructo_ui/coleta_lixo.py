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


def _objetos(geracoes) -> int:
    """Quantos objetos há nas `geracoes`. A lista do `gc.get_objects` segura também a tupla que outra linha está montando
    (`tuple(... for ...)`), e o Python levanta nela «SystemError: tupleobject.c: bad argument to internal function» (um
    cálculo em segundo plano caía por acaso, 23/12/2026). Com os `map`, cada lista nasce, é contada e some sem voltar
    ao interpretador, sem que outra linha rode com ela viva; num laço ou em `len(gc.get_objects(k))` pode rodar."""
    return sum(map(len, map(gc.get_objects, geracoes)))


def coletar_se_preciso() -> int:
    """Coleta, NESTA linha, a geração mais velha cujo contador passou do limiar (como o automático faria). Devolve a
    geração coletada ou −1. Fora da linha principal não faz nada (é justamente o que se quer evitar)."""
    global _recongelar
    if threading.current_thread() is not threading.main_thread() or _adiada:
        return -1
    limiares = gc.get_threshold()
    contagem = gc.get_count()
    ultima = min(len(limiares), len(contagem)) - 1
    geracao = -1
    for g in range(ultima, -1, -1):
        if not (limiares[g] and contagem[g] > limiares[g]):
            continue
        if g == ultima and g > 0 and _pendentes < _longas // 4:
            continue                  # VE.13: a completa só quando os novos passam de 25 % dos antigos (como o Python)
        geracao = g
        break
    if geracao >= 0 and _recongelar:
        # VE.14: com congelamento pendente, a coleta que ia sair já é a completa. Os resultados recém-chegados estão
        # nas gerações novas: a parcial os percorreria inteiros (~1,5 s com os 2,5 milhões de objetos da OBRA-7) e a
        # completa logo depois de novo; assim é uma parada só, e o que sobra vai direto para o congelado
        geracao = ultima
    if geracao >= 0:
        jovens = _objetos(range(geracao + 1)) if 0 < geracao < ultima else 0
        achados = gc.collect(geracao)
        if _recongelar and geracao == ultima:
            # M11: coleta completa feita depois da troca de projeto; o atual sai das próximas. VE.14: idem para os
            # resultados guardados (`congelar_resultados`). Antes da contagem dos 25 % (VE.13): o congelado não conta
            # entre os antigos, como no Python (a geração permanente fica fora do `long_lived_total`)
            gc.freeze()
            _recongelar = False
        _contar_longas(geracao, ultima, jovens, achados)
    return geracao


# VE.13 (16/12/2026, visualizador de esforços): o coletor automático do Python só faz a coleta completa quando os
# objetos que chegaram à geração mais velha desde a última completa passam de 25 % dos que lá estavam (o
# «long_lived_pending > long_lived_total / 4» do CPython): a completa percorre tudo o que vive (os resultados do global
# de todos os pavimentos, milhões de objetos, ~1 s parado). O temporizador só olhava o contador da geração 2 (uma
# completa a cada 10 coletas da geração 1). Mesma regra aqui: `_longas` = objetos na geração mais velha depois da
# última completa; `_pendentes` = os que sobreviveram às coletas da geração 1 desde então (os jovens antes menos os
# achados como lixo).
_longas = 0
_pendentes = 0


def _contar_longas(geracao: int, ultima: int, jovens: int, achados: int) -> None:
    global _longas, _pendentes
    if geracao == ultima:
        _longas = _objetos((ultima,))
        _pendentes = 0
    elif geracao > 0 and geracao == ultima - 1:
        _pendentes += max(0, jovens - achados)


# M11 (13/12/2026, bloqueio ao abrir a obra): o modelo lido do arquivo (OBRA-7: ~600 mil objetos) entra na geração mais
# nova do coletor; as coletas do temporizador durante a leitura e logo depois percorriam esses objetos na linha da
# interface (0,2 a 0,7 s parados de cada vez). O modelo é árvore de dados sem ciclos (medido: 0 objetos achados por uma
# coleta completa depois de soltar o projeto) e vive até o projeto ser trocado: enquanto a leitura corre, a coleta
# espera (`adiada`); quando a janela põe o projeto em uso, ele vai para a geração permanente (`gc.freeze`, como os
# módulos no `instalar`). Objeto congelado continua sendo liberado pela contagem de referências; só sai das coletas de
# ciclos. Hipótese conservadora na troca de projeto: tudo volta às coletas (`gc.unfreeze`) e só é congelado de novo
# logo depois da próxima coleta completa (quando o que sobra está vivo), para nenhum ciclo do projeto anterior ficar
# preso na geração permanente. Só no programa (`congelar_projetos()`, no app.py).
_congelar_projetos = False
_houve_projeto = False
_recongelar = False
_adiada = 0


def congelar_projetos(ligado: bool = True) -> None:
    """O app.py liga (depois do `instalar`): o projeto aberto pela janela sai das coletas de ciclos."""
    global _congelar_projetos
    _congelar_projetos = ligado


@contextmanager
def adiada():
    """Bloco (na linha da interface) em que o temporizador não coleta: a leitura do projeto noutra linha."""
    global _adiada
    _adiada += 1
    try:
        yield
    finally:
        _adiada -= 1


def congelar_projeto(projeto) -> bool:
    """A janela pôs `projeto` em uso (None: ficou sem projeto). Devolve True se congelou agora."""
    global _houve_projeto, _recongelar
    if _instalado is None or not _congelar_projetos:
        return False
    if _houve_projeto:
        gc.unfreeze()
        _recongelar = projeto is not None
        return False
    if projeto is None:
        return False
    _houve_projeto = True
    gc.freeze()
    return True


# VE.14 (17/12/2026, visualizador de esforços): os resultados guardados (o pórtico e as grelhas do global e do
# visualizador: OBRA-7, ~630 mil objetos por pórtico + 2 grelhas) ficavam na geração mais velha e cada coleta completa
# os percorria de novo (~0,8 s parado com 2,5 milhões de objetos). São árvores de dados sem ciclos (medido e testado:
# soltos, saem pela contagem de referências, sem coleta) e vivem até serem trocados: como o projeto (M11), vão para a
# geração permanente logo depois da próxima coleta completa (quando o que sobra está vivo). Objeto congelado continua
# sendo liberado pela contagem de referências quando o resultado é trocado ou a janela fecha; só sai das coletas de
# ciclos. Hipótese conservadora (a do M11): um ciclo que estiver vivo nessa hora e virar lixo depois fica preso até a
# troca de projeto (`gc.unfreeze`); fechar o visualizador deixa ~5 objetos assim.
def congelar_resultados() -> bool:
    """Resultados grandes acabaram de ser guardados: o que estiver vivo depois da próxima coleta completa sai das
    coletas de ciclos. Só no programa (`congelar_projetos()`, no app.py). Devolve True se marcou."""
    global _recongelar
    if _instalado is None or not _congelar_projetos:
        return False
    _recongelar = True
    return True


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
