"""TK.4e no Tekla de verdade (modelo de teste EST-..., Windows): parte das barras, limites das faixas e armadura nova na laje.

    python tools/bench/tekla_armaduras_parte.py

Envia dois detalhes do edifício-exemplo, a viga V1 e a laje L1 de obras de teste (apaga do modelo as peças de rodadas anteriores do Estructo), muda-os
com `tekla_mudar_armadura.cs` e confere. Não salva o modelo.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(Path(__file__).parent)]

from estructo.aplicacoes import detalhar as dt                           # noqa: E402
from estructo.modelo import arquivo, comandos                            # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from tekla_armaduras_forma import resumo                                 # noqa: E402
from tekla_armaduras_mudadas import enviar, mudar, trazer                # noqa: E402


def rodada(titulo, e, catalogo, *mudancas):
    """Envia, muda, traz, traz de novo, reenvia e traz: da segunda vez em diante, nada mudou."""
    print("\n===", titulo, flush=True)
    enviar(e, catalogo, substituir=True, apagar=True)
    trazer(e, catalogo)                                            # nada mudou
    for m in mudancas:
        mudar(*m)
    trazer(e, catalogo)
    resumo(e)
    trazer(e, catalogo)
    enviar(e, catalogo)
    trazer(e, catalogo)


def main():
    if not str(ponte.estado().get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo = ponte.catalogo()
    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    e.documentos = [d for d in e.documentos if d.nome.split(" Lance")[0] in ("S3", "P2")]
    # S3: 8 N1 e 3 N3 ø16; P2: em todos os lances, as 3 últimas barras do N2 e do N3 (uma chamada só) são ø6,3
    rodada("sapata e pilar", e, catalogo, ("S3", "N1", "parte=3", "bitola=16"),
           *(("P2", n, "parte=3", "bitola=6.3", "aco=CA-50") for n in ("N2", "N3")))

    from test_fatia_viga_grelha import caso
    projeto, v, _t, _v = caso(q=45.0)
    comandos.aplicar(v, dt.detalhar(projeto, v, ("vigas",)).diferenca)
    # V1: a primeira faixa do N4 cresce três espaços, e a do meio encolhe
    rodada("viga", v, catalogo, ("V1", "N4", "limite=435"))

    from test_fatia_laje import caso as caso_laje
    projeto, laje, _t, _l = caso_laje(carga=2.0)
    comandos.aplicar(laje, dt.detalhar(projeto, laje, ("lajes",)).diferenca)
    # L1: 5 barras c/20 com uma dobra só, feitas lá, na planta positiva
    rodada("laje", laje, catalogo, ("L1", "N2 positiva", "nova=REFORCO", "sobe=15"))


if __name__ == "__main__":
    main()
