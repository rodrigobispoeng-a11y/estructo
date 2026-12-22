"""VE.13 (16/12/2026): coletas de lixo do temporizador (`estructo_ui.coleta_lixo`) numa sessão simulada: os resultados
guardados do visualizador (ou do global) vivem na geração mais velha e o uso cria e solta objetos (com alguns ciclos).
Conta as coletas completas e o tempo parado em cada uma, como o temporizador da linha da interface as faria.

Uso: python medir_coletas.py <raiz> <modelos.pk> [voltas=300] [copias=1] [cresce=1500] [congelar=0]
(congelar=1: VE.14, os resultados lidos pedem o congelamento como o visualizador e o global fazem; só no ramo que tem
`coleta_lixo.congelar_resultados`)
(copias: o .pk lido n vezes, como os resultados de muitos pavimentos guardados pelo global; cresce: objetos que
ficam a cada gesto)
(<modelos.pk> = o GUARDAR= de `medir_visualizador_esforcos.py`; o projeto fica de fora: no app ele está congelado.)"""
import gc
import json
import pickle
import sys
import time

RAIZ, PK = sys.argv[1:3]
VOLTAS = int(sys.argv[3]) if len(sys.argv) > 3 else 300
COPIAS = int(sys.argv[4]) if len(sys.argv) > 4 else 1
CRESCE = int(sys.argv[5]) if len(sys.argv) > 5 else 1500
CONGELAR = len(sys.argv) > 6 and sys.argv[6] == "1"
sys.path.insert(0, RAIZ)
from estructo_ui import coleta_lixo

gc.collect()
gc.freeze()
gc.disable()
vivos = []
for _ in range(COPIAS):
    with open(PK, "rb") as f:
        vivos.append(pickle.load(f))
if CONGELAR:          # como no app.py (`instalar` + `congelar_projetos`) e no `carregar` do visualizador
    coleta_lixo._instalado = object()
    coleta_lixo.congelar_projetos()
    coleta_lixo.congelar_resultados()
coletas = []
inicio = [0.0]


def na_coleta(fase, info):
    if fase == "start":
        inicio[0] = time.perf_counter()
    else:
        coletas.append((info["generation"], (time.perf_counter() - inicio[0]) * 1000))


gc.callbacks.append(na_coleta)


class _No:
    def __init__(self):
        self.eu = self


guardados = []
atual = None
for volta in range(VOLTAS):
    # um gesto: a cena nova (dicionários, pontos) fica até o próximo gesto, alguns ciclos soltos e um pouco que fica
    # (caches)
    atual = [{"i": i, "p": [i, i + 1.0]} for i in range(20_000)]
    ciclos = [_No() for _ in range(500)]
    guardados.append([[k] for k in range(CRESCE)])
    del ciclos
    coleta_lixo.coletar_se_preciso()      # o temporizador (1 s) roda entre os gestos
completas = [ms for g, ms in coletas if g == 2]
print(json.dumps({"raiz": RAIZ, "voltas": VOLTAS, "copias": COPIAS, "congelar": CONGELAR, "coletas completas": len(completas),
                  "maior completa ms": round(max(completas, default=0)), "soma completas ms": round(sum(completas)),
                  "maior parcial ms": round(max((ms for g, ms in coletas if g < 2), default=0)),
                  "soma de todas ms": round(sum(ms for _g, ms in coletas)),
                  "paradas > 100 ms": [(g, round(ms)) for g, ms in coletas if ms > 100]}, ensure_ascii=False))
