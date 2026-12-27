"""TK.2b no Tekla de verdade (modelo de teste EST-..., Windows): o envio, o que foi apagado, copiado e movido lá, e o reenvio.

    python tools/bench/tekla_apagadas.py

Envia o edifício de aço de teste (apaga do modelo as peças de rodadas anteriores do Estructo), mexe com `tekla_mexer.ps1` e confere.
"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from estructo.modelo import comandos                                     # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.vinculo import depois_do_envio, nova_marca, pecas_do_modelo   # noqa: E402
from tekla_de_mentira import edificio_metalico                           # noqa: E402


def enviar(e, catalogo, apagar=False):
    lido, envio = ponte.ler(), nova_marca()
    dados = casar(edificio_para_tekla(e, catalogo), edificio_para_tekla(e), lido, False, pecas_do_modelo(e.ponte_tekla, lido))
    dados["secoes"] = []                                           # a rodada não toca no que foi feito no Tekla
    feito = ponte.gravar({**dados, "apagar_sobras": apagar, "envio": envio})
    e.ponte_tekla = depois_do_envio(e.ponte_tekla, lido, dados, feito, envio)
    print("envio", {k: feito[k] for k in ("criadas", "atualizadas", "apagadas", "avisos")}, "não recriadas:", dados["apagadas_no_tekla"],
          "mudadas lá:", dados["mudadas_no_tekla"])


def mexer(*argumentos):
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RAIZ / "tools/bench/tekla_mexer.ps1"), *argumentos],
                       capture_output=True, text=True)
    print("mexer", argumentos, r.stdout.strip(), r.stderr.strip()[:300])


def comparar(e, catalogo, apagar=()):
    lido = ponte.ler()
    plano = planejar(e, lido, catalogo)
    print("marca na malha:", [m.get("envio") for m in lido["malhas"]], "guardada:", e.ponte_tekla["envios"][-1:])
    for q in plano.linhas:
        print("  ", q)
    ids = [i for i in plano.apagados.values() if comandos.localizar(e, i)[3].nome in apagar]
    comandos.aplicar(e, plano.com_apagados(ids))
    e.ponte_tekla = plano.registro(ids)


def main():
    if not str(ponte.estado().get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo, e = ponte.catalogo(), edificio_metalico()
    enviar(e, catalogo, apagar=True)
    comparar(e, catalogo)                                          # esperado: nada mudou (fora peças feitas no Tekla que já estavam lá)
    mexer("-Apagar", "V1", "-Copiar", "V2", "-Mover", "B3")
    comparar(e, catalogo)                                          # V1 apagada, uma viga criada, B3 movida
    comparar(e, catalogo)                                          # só a V1, de novo
    enviar(e, catalogo)                                            # a V1 não volta; nenhuma criada
    comparar(e, catalogo, ["V1"])
    comparar(e, catalogo)                                          # nada mudou


if __name__ == "__main__":
    main()
