"""PRE.10: tempo e memória do global de um pré-moldado com e sem etapas de montagem.

    python tools/bench/etapas_pre_moldado.py [vãos em x] [vãos em y] [pavimentos] [etapas] [processos]

Pilares 50 × 50 cm a cada 8 × 6 m, vigas 30 × 60 cm com 5 cm de capa nas duas direções e laje maciça de 15 cm em cada pano. Cada caso roda
num processo novo; a memória é o maior pico somado dele com os filhos (Linux).
"""
from __future__ import annotations

import multiprocessing
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def edificio(nx: int, ny: int, andares: int, etapas: int):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
    from estructo.modelo import elementos as el
    from estructo.modelo import etapas_montagem as em
    from estructo.modelo import pre_moldado as pm
    e = Edificio("Bench", pavimentos=[Pavimento("Fundação", 0.0, 4.0, "Fundação"), Pavimento("Tipo", 4.0, 4.0, "Tipo", repeticoes=andares)],
                 tipo_estrutura=pm.PRE_MOLDADA)
    p = Projeto(obra=Obra("Bench", autores=["A"]))
    adicionar_edificio(p, e)
    fund, tipo = e.pavimentos
    for j in range(ny + 1):
        for i in range(nx + 1):
            q = el.Pilar(f"P{j * (nx + 1) + i + 1}", x=8.0 * i, y=6.0 * j, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                         insercao=el.INSERCOES_PILAR[0])
            el.sincronizar_lances(e, q)
            for lc in q.lances:
                lc.b = lc.h = 0.50
            e.pilares.append(q)
    linhas = [[(0.0, 6.0 * j), (8.0 * nx, 6.0 * j)] for j in range(ny + 1)] + [[(8.0 * i, 0.0), (8.0 * i, 6.0 * ny)] for i in range(nx + 1)]
    for k, pontos in enumerate(linhas, 1):
        tipo.vigas.append(el.Viga(f"V{k}", b=0.30, h=0.60, capa_h=0.05, pontos=pontos))
    for j in range(ny):
        for i in range(nx):
            x, y = 8.0 * i, 6.0 * j
            tipo.lajes.append(el.Laje(f"L{j * nx + i + 1}", espessura=0.15, contorno=[(x, y), (x + 8, y), (x + 8, y + 6), (x, y + 6)]))
    e.vento.v0 = 35.0
    e.pre_moldado.regioes, sugeridas = em.sugerir(e)
    for x, _t, _pav in em.elementos(e):
        x.regiao = e.pre_moldado.regioes[0].id
    e.pre_moldado.etapas = sugeridas[:etapas]
    for x in e.pre_moldado.etapas:
        x.vento, x.desaprumo = 0.3, True
    return p, e


def _rss_somado() -> int:
    """Bytes residentes deste processo e dos filhos dele (Linux, /proc); 0 onde não há /proc."""
    pais, rss = {}, {}
    for pid in filter(str.isdigit, os.listdir("/proc")) if os.path.isdir("/proc") else ():
        try:
            with open(f"/proc/{pid}/stat") as f:
                campos = f.read().rpartition(")")[2].split()
        except OSError:
            continue
        pais[int(pid)], rss[int(pid)] = int(campos[1]), int(campos[21]) * os.sysconf("SC_PAGE_SIZE")
    fila, soma = [os.getpid()], 0
    while fila:
        pid = fila.pop()
        soma += rss.get(pid, 0)
        fila += [f for f, p in pais.items() if p == pid]
    return soma


def _pico(parar, saida) -> None:
    while not parar.is_set():
        saida[0] = max(saida[0], _rss_somado())
        time.sleep(0.2)


def caso(args, processos, fila) -> None:
    from estructo import execucao_global as eg
    p, e = edificio(*args)
    parar, pico = threading.Event(), [0]
    t = threading.Thread(target=_pico, args=(parar, pico), daemon=True)
    t.start()
    inicio = time.perf_counter()
    r = eg.executar(p, e, ("portico", "vigas", "pilares"), processos=processos)
    total = time.perf_counter() - inicio
    parar.set()
    t.join()
    avisos = [a for a in r.avisos_portico if "γz até" in a or "sem a etapa" in a]
    fila.put((total, dict(r.duracao), pico[0] / 1e6, dict(r.erros), dict(r.erros_vigas), avisos))


def main() -> None:
    nx, ny, andares, etapas, processos = [int(a) for a in sys.argv[1:]] + [4, 3, 6, 3, 3][len(sys.argv) - 1:]
    ctx = multiprocessing.get_context("spawn")
    for n in (0, etapas):
        fila = ctx.Queue()
        x = ctx.Process(target=caso, args=((nx, ny, andares, n), processos, fila))
        x.start()
        total, duracao, pico, erros, erros_vigas, avisos = fila.get(timeout=900)
        x.join()
        print(f"{n} etapa(s): {total:.1f} s, pico {pico:.0f} MB;", ", ".join(f"{k} {v:.1f} s" for k, v in duracao.items()), erros or "", erros_vigas or "")
        print(*avisos, sep="\n")


if __name__ == "__main__":
    main()
