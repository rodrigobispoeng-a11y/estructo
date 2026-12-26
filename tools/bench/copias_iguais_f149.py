"""IU.F149 (20/12/2026): como o `ajustar_lajes_iguais.py` (IU.F107), mais os estados do J.22 guardados pelo `Historico`
(antes e depois de cada elemento) e a cópia funda de cada elemento dos pavimentos (dados do TQS), para provar que as
cópias do desfazer sem `deepcopy` deixam tudo igual. Rodar na main e no ramo e comparar as duas saídas (`cmp`).

Texto do IU.F107: retrato do domínio de apagar, mover e esticar vigas (com `ajustar_lajes` e o `Historico`), para
provar que uma otimização do domínio deixa tudo igual. Para cada obra, nos 3 pavimentos com mais vigas e lajes: apaga
uma viga de cada três (com `propagar`), move outra 5 cm e estica o vértice de outra 30 cm; de cada comando grava a
diferença ajustada inteira (campos de todas as entradas, ids novos em sequência fixa) e o edifício depois de executar,
desfazer e refazer. Rodar na main e no ramo e comparar as duas saídas (`cmp`).
Uso: `python tools/bench/copias_iguais_f149.py <raiz> <saida.txt> <obra.estr> [...]`."""
import copy
import dataclasses
import gc
import hashlib
import itertools
import json
import os
import sys

RAIZ = sys.argv[1]
sys.path.insert(0, RAIZ)

from estructo.modelo import arquivo, comandos as cm, elementos as el   # noqa: E402
from estructo.modelo.contorno_lajes import ajustar_lajes               # noqa: E402

_seq = itertools.count()
el._novo_id = lambda: f"novo-{next(_seq)}"                              # ids novos em sequência fixa


def _plano(x):
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: _plano(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, dict):
        return {str(k): _plano(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plano(v) for v in x]
    if isinstance(x, (set, frozenset)):
        return sorted(repr(_plano(v)) for v in x)
    return x


def _resumo(x) -> str:
    return hashlib.md5(json.dumps(_plano(x), sort_keys=True, default=repr).encode()).hexdigest()


def main():
    linhas = []
    for arq in sys.argv[3:]:
        pr = arquivo.abrir(arq)
        ed = pr.edificios[0]
        gc.collect()
        h = cm.Historico(pr)
        h.conferir_depois = True
        for pav in ed.pavimentos:          # a cópia funda de cada elemento é igual ao original
            for nome in ("vigas", "blocos", "sapatas", "lajes"):
                for x in getattr(pav, nome, None) or []:
                    c = copy.deepcopy(x)
                    linhas.append(f"{os.path.basename(arq)} | {pav.nome} | cópia {getattr(x, 'nome', '')} | "
                                  f"{_resumo(x) == _resumo(c)} {_resumo(c)}")
        for x in ed.pilares:
            c = copy.deepcopy(x)
            linhas.append(f"{os.path.basename(arq)} | cópia {x.nome} | {_resumo(x) == _resumo(c)} {_resumo(c)}")
        pavs = sorted(ed.pavimentos, key=lambda p: -(len(p.vigas) + len(p.lajes)))[:3]
        for pav in pavs:
            ids = [v.id for v in pav.vigas]
            for k, vid in enumerate(ids):
                if not any(v.id == vid for v in pav.vigas):
                    continue
                viga = next(v for v in pav.vigas if v.id == vid)
                acoes = {0: ("apagar", lambda: cm.apagar(ed, [vid], propagar=True)),
                         1: ("mover", lambda: cm.mover(ed, [vid], 0.0, 0.05)),
                         2: ("grip", lambda: cm.mover_vertice(ed, vid, 0, (viga.pontos[0][0] + 0.30 *
                                                                          (viga.pontos[0][0] - viga.pontos[1][0]) /
                                                                          max(1e-9, abs(viga.pontos[0][0] -
                                                                                        viga.pontos[1][0]) +
                                                                              abs(viga.pontos[0][1] -
                                                                                  viga.pontos[1][1])),
                                                                          viga.pontos[0][1]), pav.id))}
                nome, fazer = acoes[k % 3]
                rot = f"{os.path.basename(arq)} | {pav.nome} | {viga.nome} | {nome}"
                try:
                    dif = ajustar_lajes(ed, fazer())
                    r_dif = _resumo((dif.criados, dif.alterados, dif.apagados))
                    h.executar(dif)
                    r_est = _resumo(h._estados[id(h.desfazer_pilha[-1])])
                    r1 = _resumo(pav)
                    h.desfazer()
                    r0 = _resumo(pav)
                    h.refazer()
                    r2 = _resumo(pav)
                    h.desfazer()
                    linhas.append(f"{rot} | {r_dif} {r_est} {r1} {r0} {r2}")
                except cm.ComandoRecusado as e:
                    linhas.append(f"{rot} | recusado {e}")
        print(arq, len(linhas), flush=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")


if __name__ == "__main__":
    main()
