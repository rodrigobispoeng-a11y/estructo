"""Os casos de um pórtico grande resolvidos num processo novo, só deles (PG.58, 23/12/2026, memória do global da OBRA-7).

A matriz, a fatoração (~1 GB na OBRA-7) e os objetos de cada resolução saem da memória com o processo. No processo do
pórtico eles se somavam ao pórtico e, no Windows, a memória liberada não voltava ao sistema (8,6 GB no notebook). As
contas são as mesmas, na mesma ordem dos casos; o snapshot e os resultados passam por arquivo temporário. Só dentro de
`ligado()` (o processo do pórtico do global) e com `nucleo.FATOR_GRANDE` graus de liberdade ou mais. Sem Qt."""
from __future__ import annotations

import contextlib
import os
import pickle
import tempfile

_LIGADO = [False]


@contextlib.contextmanager
def ligado():
    antes, _LIGADO[0] = _LIGADO[0], True
    try:
        yield
    finally:
        _LIGADO[0] = antes


def _fora(snap) -> bool:
    from estructo.analitico.solver import nucleo
    return _LIGADO[0] and 6 * len(snap.nos) >= nucleo.FATOR_GRANDE


def casos_do_portico(snap) -> dict:
    """`combinacoes.resolver_casos(snap)`."""
    from estructo.analitico import combinacoes as cm
    return _num_processo(snap, None) if _fora(snap) else cm.resolver_casos(snap)


def casos_de(snap, montar) -> dict:
    """`montar(resolver)`, em que `resolver(snap, caso)` é o `resolver_snapshot`: o enrijecido e o VTN, que só resolvem
    parte dos casos no `snap` deles. Fora, uma passada em branco anota os casos pedidos."""
    from estructo.analitico.solver import snapshot as ss
    if not _fora(snap):
        return montar(ss.resolver_snapshot)
    pedidos: list[str] = []
    montar(lambda _s, caso: pedidos.append(caso))
    prontos = _num_processo(snap, pedidos) if pedidos else {}
    return montar(lambda _s, caso: prontos[caso])


def _num_processo(snap, casos) -> dict:
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    from estructo import processos_trabalho as pt
    pt.soltar_memorias_de_conta()                # as memórias de conta deste processo não servem ao outro
    with tempfile.TemporaryDirectory(prefix="estructo-resolver-", ignore_cleanup_errors=True) as pasta:
        entrada, saida = os.path.join(pasta, "portico.pk"), os.path.join(pasta, "resultados.pk")
        with open(entrada, "wb") as f:
            pickle.dump(snap, f, pickle.HIGHEST_PROTOCOL)
        with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"), initializer=_iniciar) as ex:
            ex.submit(_resolver, entrada, saida, casos).result()
        with open(saida, "rb") as f:             # com o outro processo já fechado
            return pickle.load(f)


def _iniciar() -> None:
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()
    _sair_com_o_pai()


def _sair_com_o_pai() -> None:
    """O Cancelar termina o processo do pórtico, que não tem como avisar este: ele sai quando o pai some."""
    import multiprocessing
    import threading
    from multiprocessing.connection import wait
    pai = multiprocessing.parent_process()

    def vigiar():
        wait([pai.sentinel])
        os._exit(1)
    if pai is not None:
        threading.Thread(target=vigiar, name="sair-com-o-pai", daemon=True).start()


def _resolver(entrada: str, saida: str, casos) -> None:
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.solver import snapshot as ss
    with open(entrada, "rb") as f:
        snap = pickle.load(f)
    os.remove(entrada)
    prontos = cm.resolver_casos(snap) if casos is None else {c: ss.resolver_snapshot(snap, c) for c in casos}
    with open(saida, "wb") as f:
        pickle.dump(prontos, f, pickle.HIGHEST_PROTOCOL)
