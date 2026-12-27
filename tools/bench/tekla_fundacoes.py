"""TK.3d no Tekla de verdade (modelo de teste EST-..., Windows): o edifício-exemplo já enviado, com sapatas movidas, copiadas e apagadas lá.

    python tools/bench/tekla_fundacoes.py

O modelo aberto precisa ter o edifício-exemplo do último envio. Só compara; o que muda no modelo é o `tekla_mexer.ps1`.
"""
import sys

from tekla_apagadas import RAIZ, comparar, mexer                         # noqa: I001 (põe a raiz no caminho)

from estructo.modelo import arquivo
from estructo.tekla import ponte_windows as ponte


def main():
    if not str(ponte.estado().get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    e, catalogo = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0], ponte.catalogo()
    e.ponte_tekla = {"envios": [""], "pecas": {}}
    comparar(e, catalogo)                                          # nada mudou (fora peças feitas no Tekla que já estavam lá)
    mexer("-Apagar", "S8", "-Copiar", "S6", "-Mover", "S5")
    comparar(e, catalogo)                                          # S5 movida e solta do pilar, uma sapata criada, S8 apagada
    comparar(e, catalogo)                                          # só a S8, de novo


if __name__ == "__main__":
    main()
