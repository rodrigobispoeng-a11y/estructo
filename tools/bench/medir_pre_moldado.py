"""MT.2: tempo dos comandos da laje alveolar numa obra pré-moldada de 8 × 6 vãos e 4 pavimentos tipo, pelo domínio (sem tela).

    PYTHONPATH=<raiz> python tools/bench/medir_pre_moldado.py <raiz> [PERFIL]
"""
from __future__ import annotations

import copy
import cProfile
import pstats
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))

from estructo.modelo import alveolares as al  # noqa: E402
from estructo.modelo import comandos as cm  # noqa: E402
from estructo.modelo.elementos import Abertura, Laje, Viga  # noqa: E402


def obra(nx: int = 8, ny: int = 6, pavimentos: int = 4):
    from estructo.modelo.ids import novo_id
    from tests.test_peca_pre_moldada_pre4 import portico
    projeto, e = portico(xs=(0.0, 7.0))
    base = e.pavimentos[1]
    while len(e.pavimentos) < pavimentos + 1:
        outro = copy.deepcopy(base)
        outro.id, outro.nome, outro.pilares = novo_id(), f"P{len(e.pavimentos)}", []
        outro.cota = e.pavimentos[-1].cota + 3.5
        e.pavimentos.append(outro)
    for pav in e.pavimentos[1:]:
        pav.vigas = [Viga(f"V{j + 1}", pontos=[(0, 5.0 * j), (7.0 * nx, 5.0 * j)], b=0.30, h=0.50) for j in range(ny + 1)] \
            + [Viga(f"V{ny + 2 + i}", pontos=[(7.0 * i, 0), (7.0 * i, 5.0 * ny)], b=0.30, h=0.50) for i in range(nx + 1)]
        pav.lajes = [Laje(f"L{j * nx + i + 1}", contorno=[(7.0 * i, 5.0 * j), (7.0 * i + 7, 5.0 * j), (7.0 * i + 7, 5.0 * j + 5), (7.0 * i, 5.0 * j + 5)],
                          espessura=0.12) for j in range(ny) for i in range(nx)]
    return projeto, e


def main() -> None:
    projeto, e = obra()
    h = cm.Historico(projeto)
    secao = al.secao_por_medidas("Teste 20", 1.20, 0.20, 6, 0.15, 0.14)
    pav = e.pavimentos[1]

    def medir(nome, fazer, voltar=None, vezes=5):
        tempos, perfil = [], cProfile.Profile()
        for k in range(vezes):
            t = time.perf_counter()
            if len(sys.argv) > 2:
                perfil.enable()
            fazer(k)
            perfil.disable()
            tempos.append(1000 * (time.perf_counter() - t))
            if voltar:
                voltar()
        print(f"{nome:46s} 1ª {tempos[0]:8.1f}   mediana {sorted(tempos)[len(tempos) // 2]:8.1f} ms", flush=True)
        if len(sys.argv) > 2:
            pstats.Stats(perfil).sort_stats("cumtime").print_stats("estructo", 14)

    medir("uma laje vira alveolar", lambda k: h.executar(al.distribuir_nas_lajes(e, [pav.lajes[k].id], secao, 0.05)), h.desfazer)
    medir("um pavimento (48 lajes)", lambda k: h.executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.05)), h.desfazer, 3)
    for p in e.pavimentos[1:]:
        h.executar(al.distribuir_nas_lajes(e, [x.id for x in p.lajes], secao, 0.05))
    medir("abertura nova numa laje", lambda k: h.executar(cm.criar(e, Abertura("F", laje_id=pav.lajes[k].id, contorno=[
        (7.0 * k + 3, 2), (7.0 * k + 4, 2), (7.0 * k + 4, 3), (7.0 * k + 3, 3)]), pav.id)), h.desfazer)
    medir("mover uma viga 10 cm", lambda k: h.executar(cm.mover(e, [pav.vigas[k + 1].id], 0.0, 0.10)), h.desfazer)
    medir("alterar a capa do pavimento", lambda k: h.executar(al.alterar(e, [x.id for x in pav.lajes], capa=0.06 + 0.01 * k)), h.desfazer, 3)
    from estructo.aplicacoes import painel_alveolar_desenho as pa
    from estructo.geometria.solidos import solidos_do_edificio
    from estructo.modelo import pecas_alveolares as pp
    medir("nomes dos painéis de um pavimento", lambda k: pp.nomes(e, pav.id))
    medir("posições dos painéis da obra", lambda k: pp.posicoes(e))
    medir("avisos dos painéis", lambda k: pp.avisos(e), vezes=2)
    medir("sólidos do edifício", lambda k: solidos_do_edificio(e), vezes=3)
    docs = []
    medir("desenhar os painéis", lambda k: docs.append(pa.documentos(e)), vezes=2)
    print(len(docs[0]), "desenhos;", sum(len(x.nervura.paineis) for p in e.pavimentos for x in p.lajes if x.nervura), "painéis")


if __name__ == "__main__":
    main()
