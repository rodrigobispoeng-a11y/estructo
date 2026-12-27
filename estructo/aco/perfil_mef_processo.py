"""MET.24f: o segundo lado do colapso de `perfil_mef` num processo de trabalho, ao mesmo tempo que o primeiro. Sem Qt.

A barra torta para um lado e para o outro são duas contas iguais em tamanho e independentes. Quem passa da carga em que o outro já parou desiste: não é o
menor. O resultado não depende de qual acaba antes, porque quem fica com o menor colapso vai sempre até o fim.
"""
from __future__ import annotations

import math
import multiprocessing
import os
from collections.abc import Callable
from concurrent.futures import Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool

from estructo import processos_trabalho as pt

_MODELO = _LIMITES = None


class Desistiu(Exception):
    """Este lado já passou da carga em que o outro parou."""


def _iniciar(d, op, limites) -> None:
    global _MODELO, _LIMITES
    from estructo.aco import perfil_mef as pf
    pt.preparar_processo_de_trabalho()
    _MODELO, _LIMITES = pf.Modelo(d, op), limites


def _colapso(dados: dict):
    """O colapso no processo de trabalho; None se passou do outro."""
    try:
        with pt.um_fio_de_algebra():
            r = _MODELO.colapso(**dados, avanco=lambda p: conferir(p, _LIMITES[0]))
    except Desistiu:
        return None
    _LIMITES[1] = r.fator * r.gama
    return r


def conferir(p: float, limite: float) -> None:
    if p > limite * (1 + 1e-9):
        raise Desistiu


class Ajudante:
    """Um processo de trabalho com o mesmo modelo, criado na primeira vez em que há dois lados a calcular."""

    def __init__(self, d, op) -> None:
        self.dados, self.ex, self.limites = (d, op), None, None
        self.serve = not multiprocessing.current_process().daemon and pt.numero_de_processos(os.cpu_count(), pt.memoria_livre_mb()) > 1

    def __enter__(self) -> Ajudante:
        return self

    def __exit__(self, erro, *_) -> None:
        if self.ex is not None:
            if erro is None:
                self.ex.shutdown()
            else:
                pt.encerrar_processos(self.ex)

    def lancar(self, dados: dict) -> Future | None:
        """Começa um lado. None: não deu para abrir o processo, e os lados se calculam um depois do outro."""
        if not self.serve:
            return None
        try:
            if self.ex is None:
                pt.limitar_fios_de_algebra()
                contexto = multiprocessing.get_context("spawn")
                self.limites = contexto.Array("d", [math.inf, math.inf])
                self.ex = ProcessPoolExecutor(1, contexto, _iniciar, (*self.dados, self.limites))
            self.limites[:] = [math.inf, math.inf]
            return self.ex.submit(_colapso, dados)
        except (OSError, BrokenProcessPool):
            self.serve = False
            return None

    def os_dois(self, calcular: Callable, aqui: dict, la: dict, avanco: Callable[[float], None] | None):
        """O menor dos colapsos `calcular(**aqui)`, neste processo, e o do lado `la`, no outro."""
        tarefa = self.lancar(la)
        if tarefa is None:
            return None

        def anda(p: float) -> None:
            nonlocal carga
            carga = p
            if avanco is not None:
                avanco(p)
            conferir(p, self.limites[1])
        carga = 0.0
        try:
            um = calcular(**aqui, avanco=anda)
            self.limites[0] = um.fator * um.gama
        except Desistiu:
            um = None
        while not wait([tarefa], 0.2).done:
            if avanco is not None:
                avanco(carga)
        try:
            outro = tarefa.result()
        except BrokenProcessPool:                                                 # sem memória, ou fechado por fora
            self.serve = False
            return None if um is None else min((um, calcular(**la, avanco=avanco)), key=lambda c: c.fator)
        return min((c for c in (um, outro) if c is not None), key=lambda c: c.fator)
