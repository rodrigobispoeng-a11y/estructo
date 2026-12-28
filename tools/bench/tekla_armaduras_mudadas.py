"""TK.4c no Tekla de verdade (modelo de teste EST-..., Windows): armaduras enviadas, mudadas lá, trazidas ao detalhe e reenviadas.

    python tools/bench/tekla_armaduras_mudadas.py

Envia o edifício-exemplo com as armaduras de quatro detalhes (apaga do modelo as peças de rodadas anteriores do Estructo), muda-as com
`tekla_mudar_armadura.cs` e confere. Não salva o modelo.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.desenho import relacao_ferros as rf                        # noqa: E402
from estructo.modelo import arquivo, comandos                            # noqa: E402
from estructo.tekla import armaduras as arm                              # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.armaduras_novas import do_envio                       # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.receber_armaduras import sem_as_mudadas              # noqa: E402
from estructo.tekla.vinculo import depois_do_envio, nova_marca, pecas_do_modelo   # noqa: E402

DETALHES = ("S3", "B3", "P2", "P12")


def enviar(e, catalogo, substituir=False, apagar=False):
    sem_catalogo, lido, envio, t = edificio_para_tekla(e), ponte.ler(), nova_marca(), time.time()
    conhecidas = pecas_do_modelo(e.ponte_tekla, lido)
    dados = casar(edificio_para_tekla(e, catalogo), sem_catalogo, lido, substituir, conhecidas)
    dados["secoes"] = []                                           # a rodada não toca no que foi feito no Tekla
    donos: list = []
    barras, _ = arm.armaduras_do_edificio(e, donos)
    barras, de_la = do_envio(e, barras, donos, lido, conhecidas, substituir)
    armaduras, avisos = arm.armaduras_para_tekla(barras, sem_catalogo, catalogo)
    avisos += de_la
    armaduras, ficam = sem_as_mudadas(armaduras, lido, conhecidas, substituir)
    feito = ponte.gravar({**dados, "armaduras": armaduras, "apagar_sobras": apagar, "envio": envio})
    e.ponte_tekla = depois_do_envio(e.ponte_tekla, lido, dados, feito, envio)
    print("envio", {k: feito[k] for k in ("criadas", "atualizadas", "apagadas", "armaduras")}, f"{time.time() - t:.0f} s", avisos + ficam + feito["avisos"])


def mudar(*argumentos):
    """Muda no Tekla e para a rodada se não conseguiu: um canal travado só volta reabrindo o Tekla."""
    pasta = ponte.pasta_do_tekla()
    r = subprocess.run([str(ponte.programa(pasta, Path(__file__).with_name("tekla_mudar_armadura.cs"))), *argumentos], check=False, capture_output=True,
                       encoding="utf-8", errors="replace", timeout=60, env={**os.environ, "ESTRUCTO_TEKLA_BIN": str(pasta)})
    print("mudar", argumentos, r.stdout.strip(), r.stderr.strip()[:1500], flush=True)
    if r.returncode:
        sys.exit("a mudança não foi feita no Tekla; a rodada parou aqui")


def trazer(e, catalogo):
    t = time.time()
    lido = ponte.ler()
    print("lidas", len(lido["armaduras"]), "armaduras,", sum(len(r["barras"]) for r in lido["armaduras"]), "barras em", f"{time.time() - t:.1f} s")
    t = time.time()
    plano = planejar(e, lido, catalogo)
    print(f"comparar {time.time() - t:.1f} s")
    for q in plano.linhas:
        print("  ", q)
    comandos.aplicar(e, plano.diferenca)
    e.ponte_tekla = plano.registro()


def main():
    if not str(ponte.estado().get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    e, catalogo = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0], ponte.catalogo()
    e.documentos = [d for d in e.documentos if d.nome.split(" Lance")[0] in DETALHES]
    nome = {b["bitola"].rstrip("0").rstrip("."): b["bitola"] for b in catalogo["barras"] if "50" in b["aco"]}
    ca50 = next(b["aco"] for b in catalogo["barras"] if "50" in b["aco"])
    enviar(e, catalogo, substituir=True, apagar=True)
    trazer(e, catalogo)                                            # esperado: nada mudou nas armaduras
    mudar("S3", "N1", f"bitola={nome['16']}")
    mudar("S3", "N2", "passo=200")
    mudar("B3", "N2", "apagar")
    mudar("P12", "N2", f"bitola={nome['6.3']}", f"aco={ca50}")
    enviar(e, catalogo)                                            # as mudadas ficam como estão lá, com o aviso
    trazer(e, catalogo)                                            # S3 N1 e N2 e P12 N2 vêm; B3 N2 é listada
    for d in e.documentos:
        print(d.nome, d.verificacao, [(p.marca, p.bitola_mm, p.quantidade, p.espacamento_cm) for p in rf.posicoes(d)])
    trazer(e, catalogo)                                            # só a B3 N2, de novo
    enviar(e, catalogo, substituir=True)                           # «Refazer também»: a B3 volta a ter a N2
    trazer(e, catalogo)                                            # nada mudou


if __name__ == "__main__":
    main()
