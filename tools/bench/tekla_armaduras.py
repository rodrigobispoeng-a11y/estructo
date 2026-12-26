"""TK.4 no Tekla de verdade (modelo de teste EST-..., Windows): o edifício-exemplo com as armaduras, enviado duas vezes.

    python tools/bench/tekla_armaduras.py [NOMES,DE,ELEMENTOS]

Apaga do modelo as peças de rodadas anteriores do Estructo. Com nomes (P1,S4), só as armaduras deles.
"""
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.modelo import arquivo                                      # noqa: E402
from estructo.tekla import armaduras as arm                              # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.vinculo import depois_do_envio, nova_marca, pecas_do_modelo   # noqa: E402


def enviar(e, catalogo, nomes):
    sem_catalogo, lido, envio, t = edificio_para_tekla(e), ponte.ler(), nova_marca(), time.time()
    dados = casar(edificio_para_tekla(e, catalogo), sem_catalogo, lido, True, pecas_do_modelo(e.ponte_tekla, lido))
    dados["secoes"] = []                                           # a rodada não toca no que foi feito no Tekla
    barras, _ = arm.armaduras_do_edificio(e)
    armaduras, avisos = arm.armaduras_para_tekla(barras, sem_catalogo, catalogo)
    armaduras, ficam = arm.nas_pecas_do_envio([a for a in armaduras if not nomes or a["nome"] in nomes], dados)
    print("a enviar:", len(dados["pecas"]), "peças,", arm.quantas(armaduras), "barras em", sum(len(a["barras"]) for a in armaduras), "grupos,",
          len(armaduras), "peças armadas; avisos:", avisos + ficam)
    feito = ponte.gravar({**dados, "armaduras": armaduras, "apagar_sobras": True, "envio": envio})
    e.ponte_tekla = depois_do_envio(e.ponte_tekla, lido, dados, feito, envio)
    print("envio", {k: feito[k] for k in ("criadas", "atualizadas", "apagadas", "armaduras")}, f"{time.time() - t:.0f} s")
    for a in feito["avisos"]:
        print("   aviso:", a)
    print("no Tekla:", ponte.ler()["outros"])


def main():
    if not str(ponte.estado().get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    nomes = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else set()
    e, catalogo = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0], ponte.catalogo()
    print("barras no catálogo:", len(catalogo["barras"]))
    enviar(e, catalogo, nomes)
    enviar(e, catalogo, nomes)                                     # esperado: nada criado, e todas as armaduras já iguais


if __name__ == "__main__":
    main()
