"""Vigia de travamento da interface (IU.F3, pedido do Eng. Rodrigo de 04/12/2026 18h22 Cuiabá: «a interface do
estructo deve ser extremamente fluida»).

Um relógio do Qt bate na linha da interface a cada `BATIDA_MS`; uma linha comum do Python confere as batidas. Quando a
interface fica mais de `LIMITE_S` sem bater (um comando segurou a linha da interface), a vigia amostra a pilha da linha
da interface a cada décimo de segundo enquanto durar e, quando ela volta, grava no registro de falhas
(`registro/estructo-AAAA-MM-DD.log`) quanto tempo durou e onde a interface estava presa: a pilha mais amostrada (onde
o tempo foi gasto) e a do começo (o comando que travou). É o que permite achar no computador do usuário o comando que
falta ir para segundo plano ou ganhar janela de andamento (`janelas.andamento_passos`).

A vigia só lê: não interrompe nada e não toca em objeto do Qt fora da linha da interface. Uma pausa da máquina
(suspensão) não conta: se a própria linha da vigia ficou mais de 30 s sem acordar, a medida é descartada.
"""
from __future__ import annotations

import os
import sys
import threading
import time
import traceback
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, QTimer

BATIDA_MS = 100
LIMITE_S = 1.0               # interface parada por mais que isto vira registro
AMOSTRA_S = 0.1
PROFUNDIDADE = 12            # quadros da pilha guardados (os mais internos)
SUSPENSAO_S = 30.0           # a linha da vigia sem acordar por mais que isto: máquina suspensa, não a interface
DESLIGAR = "ESTRUCTO_SEM_VIGIA"
# CN.1 (16/12/2026): parada maior que isto já vai para o registro ENQUANTO dura (uma vez por travamento). O registro só
# era gravado quando a interface voltava; o travamento que nunca volta (o programa é encerrado pelo Gerenciador de
# tarefas) não deixava rastro: os dois do editor de armaduras, em 12/12 e 14/12, só apareceram no registro do Windows.
PROVISORIO_S = 10.0


@dataclass
class Travamento:
    duracao: float                                  # s
    pilha_mais_vista: str
    pilha_inicial: str
    amostras: int
    funcoes: list[str] = field(default_factory=list)   # as funções da pilha mais vista, da externa para a interna

    def texto(self) -> str:
        return (f"A interface ficou {self.duracao:.1f} s sem responder ({self.amostras} amostras).\n"
                f"Onde o tempo foi gasto (pilha mais vista):\n{self.pilha_mais_vista}\n"
                f"No começo:\n{self.pilha_inicial}")


def _pilha(quadro) -> tuple[str, list[str]]:
    resumo = traceback.extract_stack(quadro)[-PROFUNDIDADE:]
    return "".join(traceback.format_list(resumo)), [q.name for q in resumo]


class VigiaTravamento(QObject):
    """`escrever(titulo, texto)` grava o travamento (o `RegistroDeFalhas.escrever`); `ao_travar(t)` é chamado da
    linha da vigia (para os testes e a contagem)."""

    def __init__(self, escrever: Callable[[str, str], object] | None = None, limite: float = LIMITE_S,
                 batida_ms: int = BATIDA_MS, relogio: Callable[[], float] = time.monotonic,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.escrever, self.limite, self.relogio = escrever, float(limite), relogio
        self.travamentos: list[Travamento] = []
        self.provisorios: list[Travamento] = []          # CN.1: os gravados com a interface ainda parada
        self.provisorio = PROVISORIO_S
        self.ao_travar: Callable[[Travamento], None] | None = None
        self._linha_interface = threading.get_ident()
        self._ultima = relogio()
        self._parar = threading.Event()
        self._fio: threading.Thread | None = None
        self.relogio_qt = QTimer(self)
        self.relogio_qt.setInterval(int(batida_ms))
        self.relogio_qt.timeout.connect(self._bater)

    def _bater(self) -> None:
        self._ultima = self.relogio()

    def iniciar(self) -> VigiaTravamento:
        if self._fio is not None:
            return self
        self._linha_interface = threading.get_ident()
        self._bater()
        self.relogio_qt.start()
        self._parar.clear()
        self._fio = threading.Thread(target=self._vigiar, name="vigia-travamento", daemon=True)
        self._fio.start()
        return self

    def parar(self) -> None:
        self.relogio_qt.stop()
        self._parar.set()
        if self._fio is not None:
            self._fio.join(timeout=2.0)
        self._fio = None

    # --- linha da vigia ----------------------------------------------------------------------------------------------
    def _vigiar(self) -> None:
        amostras: Counter = Counter()
        funcoes: dict[str, list[str]] = {}
        inicial = ""
        comeco = None
        provisorio = False
        antes = self.relogio()
        while not self._parar.wait(AMOSTRA_S):
            agora = self.relogio()
            if agora - antes > SUSPENSAO_S:
                # a própria vigia dormiu demais: a máquina foi suspensa; não é a interface (uma extensão em C que
                # segura o GIL atrasa a vigia só pelo tempo da chamada, e isso conta)
                amostras.clear()
                comeco = None
                self._ultima = agora
            antes = agora
            parada = agora - self._ultima
            if parada > self.limite:
                quadro = sys._current_frames().get(self._linha_interface)
                if quadro is None:
                    continue
                texto, nomes = _pilha(quadro)
                del quadro
                if comeco is None:
                    comeco, inicial = self._ultima, texto
                amostras[texto] += 1
                funcoes.setdefault(texto, nomes)
                if not provisorio and parada >= self.provisorio:
                    provisorio = True
                    mais, _n = amostras.most_common(1)[0]
                    self._registrar(Travamento(round(parada, 2), mais, inicial, sum(amostras.values()), funcoes[mais]),
                                    "Interface travada (ainda parada)")
            elif comeco is not None:
                mais, n = amostras.most_common(1)[0]
                t = Travamento(round(self._ultima - comeco, 2), mais, inicial, sum(amostras.values()), funcoes[mais])
                amostras.clear()
                funcoes.clear()
                comeco = None
                provisorio = False
                self._registrar(t)

    def _registrar(self, t: Travamento, titulo: str = "Interface travada") -> None:
        final = titulo == "Interface travada"
        (self.travamentos if final else self.provisorios).append(t)
        if self.escrever is not None:
            try:
                self.escrever(titulo, t.texto())
            except OSError:
                pass
        if final and self.ao_travar is not None:
            self.ao_travar(t)


def instalar(app, registro=None, limite: float = LIMITE_S) -> VigiaTravamento | None:
    """Liga a vigia na aplicação (o `app.py`, depois do registro de falhas). `ESTRUCTO_SEM_VIGIA=1` desliga."""
    if os.environ.get(DESLIGAR):
        return None
    vigia = VigiaTravamento(registro.escrever if registro is not None else None, limite, parent=app)
    app.aboutToQuit.connect(vigia.parar)
    return vigia.iniciar()
