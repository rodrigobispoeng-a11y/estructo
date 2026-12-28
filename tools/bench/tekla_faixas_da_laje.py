"""TK.4f no Tekla de verdade (modelo de teste EST-..., Windows): barras do cálculo mudadas na planta da laje e armadura inclinada.

    python tools/bench/tekla_faixas_da_laje.py

Envia a laje L1 da obra de teste (apaga do modelo as peças de rodadas anteriores do Estructo), muda-a com `tekla_mudar_armadura.cs` e confere. Não
salva o modelo.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(Path(__file__).parent)]

from estructo.aplicacoes import detalhar as dt                           # noqa: E402
from estructo.modelo import comandos                                     # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from tekla_armaduras_parte import rodada                                 # noqa: E402


def main():
    if not str(ponte.estado().get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    from test_fatia_laje import caso
    projeto, laje, _t, _l = caso(carga=2.0)
    comandos.aplicar(laje, dt.detalhar(projeto, laje, ("lajes",)).diferenca)
    # positiva: 15 das 53 N1 com ø10 (viram a N3), a N2 c/15 e um reforço a 45° (N4); negativa: todas as N1 com ø8
    rodada("laje", laje, ponte.catalogo(), ("L1", "N1 positiva", "parte=15", "bitola=10"), ("L1", "N2 positiva", "passo=150"),
           ("L1", "N2 positiva", "nova=REFORCO", "sobe=15", "giro=45"), ("L1", "N1 negativa", "bitola=8"))


if __name__ == "__main__":
    main()
