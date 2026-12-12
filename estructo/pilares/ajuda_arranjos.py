"""G2 (12/12/2026, ranking de desempenho; ordem do Eng. Rodrigo G1 → G3 → G2): arranjos do MESMO lance avaliados nos
processos de trabalho que ficaram sem lance. Sem Qt.

Na OBRA-3 R02 o 1º passo dos pilares acabava aos 46 s em dois processos e o P20 (lance esbelto, λ > 90: método geral
refeito em cada arranjo, D-1842) seguia sozinho até os 81 s. Com o G2, quem processa o lance (o «dono») publica os
arranjos que ainda vai avaliar; os processos ociosos («ajudantes») pegam os seguintes, na ordem do catálogo, e
devolvem o que o PG.22 já guarda de cada arranjo avaliado: o motivo da recusa ou, do que passa, os aproveitamentos
das seções e as seções do lance (VI.10d7, PG.37).

Regra de aceite do Eng. Rodrigo (plano diretor): vale o 1º arranjo válido na ORDEM ORIGINAL e o resultado é idêntico
ao da busca em série. Por isso:
- o dono percorre o catálogo na ordem de sempre; cada arranjo é avaliado por um processo só (quem o reserva primeiro,
  `setdefault` no gerente); o que o ajudante avaliou entra no `menor_arranjo` pelo mesmo caminho da memória do PG.22
  (a mesma função, com os mesmos argumentos, em outro processo: os mesmos números, que voltam do pickle exatos);
- erro de qualquer espécie no ajudante = o dono avalia ele mesmo (na dúvida, recalcula);
- só os lances cujas seções dependem da armadura (seções None, fora do N-M-1/r) e sem a prévia das faixas do
  pilar-parede (filtro com estado, VI.10d7) usam ajudantes; os demais seguem como antes;
- quando o dono acha o arranjo válido, o trabalho fecha: os ajudantes descartam o que ainda não começaram (o que já
  avaliaram além dele é só conta perdida, nunca muda a escolha).

O gerente (`multiprocessing.Manager`) é aberto pelo `dimensionamento.dimensionar_pilares` com processos > 1; os
ajudantes são tarefas do mesmo `ProcessPoolExecutor` (`ajudar`), enviadas só quando há processo sem lance, e saem
quando o processo principal precisa da vaga (`vagas`) ou no fim.
"""
from __future__ import annotations

import os
import pickle
import queue
import time

_CANAL = None            # (fila, estado, resultados, trabalhos) do gerente, no processo de trabalho
_CONTADOR = [0]
ESPERA = 0.05            # s entre consultas do ajudante sem item e do dono esperando um arranjo
_CHAVE_VAGAS = ("vagas",)
_CHAVE_FIM = ("fim",)


def abrir():
    """No processo principal: o gerente e o canal (para os `initargs` dos processos de trabalho)."""
    import multiprocessing as mp
    gerente = mp.Manager()
    canal = (gerente.Queue(), gerente.dict(), gerente.dict(), gerente.dict())
    canal[1][_CHAVE_VAGAS] = 0
    return gerente, canal


def definir_canal(canal) -> None:
    """No processo de trabalho (initializer)."""
    global _CANAL
    _CANAL = canal


def canal():
    return _CANAL


# ---------------------------------------------------------------------------------------------------------------- dono
class Trabalho:
    """O lado do dono: os arranjos `indices` do catálogo (na ordem) publicados para os ajudantes."""

    def __init__(self, canal_, args, indices):
        self.fila, self.estado, self.resultados, self.trabalhos = canal_
        _CONTADOR[0] += 1
        self.id = f"{os.getpid()}-{_CONTADOR[0]}"
        self.indices = list(indices)
        self.trabalhos[self.id] = pickle.dumps(args, protocol=5)
        for i in self.indices[1:]:                   # o 1º o dono faz já
            self.fila.put((self.id, i))

    def reservar(self, i) -> bool:
        """True quando o dono fica com o arranjo i (ninguém o pegou antes)."""
        return self.estado.setdefault((self.id, i), "dono") == "dono"

    def proximo_livre(self, depois_de):
        """O próximo índice depois de `depois_de` que o dono conseguiu reservar, ou None."""
        for j in self.indices:
            if j > depois_de and (self.id, j) not in self.estado and self.reservar(j):
                return j
        return None

    def resultado(self, i):
        """O que o ajudante devolveu do arranjo i: ("ok", valor do PG.22), ("erro", None), ou None se não acabou."""
        v = self.resultados.get((self.id, i))
        return None if v is None else pickle.loads(v)

    def fechar(self) -> None:
        try:
            self.estado[(self.id, "fim")] = True
            self.trabalhos.pop(self.id, None)
        except Exception:          # noqa: BLE001 — gerente já fechado (cancelamento): nada a limpar
            pass


def publicar(args, indices):
    """Um `Trabalho` quando este processo tem canal e há ao menos 2 arranjos a avaliar; senão None."""
    if _CANAL is None or len(indices) < 2:
        return None
    try:
        return Trabalho(_CANAL, args, indices)
    except Exception:              # noqa: BLE001 — argumento sem pickle ou gerente fora: sem ajuda, como antes
        return None


# ------------------------------------------------------------------------------------------------------------ ajudante
def ajudar(vaga: int) -> int:
    """Tarefa do ajudante no processo de trabalho: avalia arranjos publicados até o processo principal pedir a vaga
    (`vagas` ≤ vaga) ou fechar (`fim`). Devolve quantos avaliou."""
    from estructo.pilares.arranjos import _preparar, valor_guardado
    fila, estado, resultados, trabalhos = _CANAL
    feitos = 0
    contextos: dict = {}
    while not estado.get(_CHAVE_FIM, False) and vaga < estado.get(_CHAVE_VAGAS, 0):
        try:
            tid, i = fila.get(timeout=ESPERA)
        except queue.Empty:
            continue
        if estado.get((tid, "fim"), False) or estado.setdefault((tid, i), f"ajudante {os.getpid()}") == "dono":
            continue
        if estado.get((tid, i)) != f"ajudante {os.getpid()}":
            continue
        try:
            if tid not in contextos:
                args = pickle.loads(trabalhos[tid])
                contextos.clear()
                contextos[tid] = (args, _preparar(*args))
            args, (cat, secoes, avaliar) = contextos[tid]
            res = avaliar(cat[i])
            v = valor_guardado(res, secoes, args[3])
            saida = ("ok", v) if v is not None else ("erro", None)
        except Exception:          # noqa: BLE001 — o dono refaz (na dúvida, recalcula)
            saida = ("erro", None)
        try:
            resultados[(tid, i)] = pickle.dumps(saida, protocol=5)
        except Exception:          # noqa: BLE001
            resultados[(tid, i)] = pickle.dumps(("erro", None), protocol=5)
        feitos += 1
    return feitos


def esperar(trabalho: Trabalho, i, avaliar_outro):
    """O dono espera o arranjo i que um ajudante pegou; enquanto isso avalia ele mesmo os seguintes que ainda estão
    livres (`avaliar_outro(j)`). Devolve o valor do PG.22 do arranjo i, ou None (avaliar no dono)."""
    j = i
    while True:
        r = trabalho.resultado(i)
        if r is not None:
            return r[1] if r[0] == "ok" else None
        j = trabalho.proximo_livre(j)
        if j is not None:
            avaliar_outro(j)
        else:
            time.sleep(ESPERA / 5)
            j = i
