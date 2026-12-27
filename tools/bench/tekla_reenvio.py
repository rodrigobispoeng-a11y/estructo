"""TK.2 no Tekla de verdade: importa o modelo de teste aberto (EST-...), muda a seção de uma viga feita no Tekla e reenvia ao mesmo modelo.
O número de peças não pode mudar, a viga recebe a seção nova e a comparação seguinte não acha diferença.

    python tools/bench/tekla_reenvio.py
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path.insert(0, str(RAIZ))

from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.receber import ler_modelo                            # noqa: E402


def main():
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    r = ler_modelo(lido, "OBRA-1")
    vigas = [v for p in r.e.pavimentos for v in p.vigas if v.b and not v.perfil and not r.origem[v.id][0].dados.get("id")]
    for v in vigas:
        v.h += 0.05
    catalogo = ponte.catalogo()
    pronto = casar(edificio_para_tekla(r.e, catalogo), edificio_para_tekla(r.e), lido)
    print("do Tekla:", [v.nome for v in vigas], "seções:", pronto["secoes"], "reconhecidas:", pronto["reconhecidas"],
          "de outra obra:", sum(bool(d.get("guid")) for d in pronto["pecas"]), "de", len(pronto["pecas"]))
    feito = ponte.gravar(pronto)
    print({k: feito[k] for k in ("criadas", "atualizadas", "apagadas", "secoes", "avisos")})
    depois = ponte.ler()
    print("peças antes e depois:", len(lido["pecas"]), len(depois["pecas"]))
    print(planejar(r.e, depois, catalogo).linhas)


if __name__ == "__main__":
    main()
