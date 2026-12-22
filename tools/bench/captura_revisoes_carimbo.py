"""Captura da tabela de revisões do carimbo do escritório num template sintético (colunas 0/15/30/154,6/175 mm):
mostra onde a data, a revisão e o desenhista caem nas células. Uso: python tools/bench/captura_revisoes_carimbo.py
SAIDA.png [arquivo do template]"""
from __future__ import annotations

import os
import sys
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    from estructo.desenho import carimbo as cb
    from estructo.desenho import folha as fl
    from estructo.desenho import fonte_romans as fr
    from estructo.desenho import template_escritorio as te
    from estructo.modelo.pranchas import CriteriosPranchas
    from tests.test_carimbo_p7b import _projeto
    from tests.test_carimbo_revisoes_alinhadas_20_12 import _template
    caminho = sys.argv[2] if len(sys.argv) > 2 else _template(os.path.join(tempfile.mkdtemp(), te.NOME_ARQUIVO))
    os.environ[te.VARIAVEL] = str(caminho)
    projeto, ed, _ = _projeto()
    projeto.obra.autores = ["Rodrigo de Almeida Bispo | Eng. Civil"]   # DES. = sigla do autor (20/12/2026)
    f = next(x for x in ed.folhas if x.conteudo == "Armação de fundações")
    c = CriteriosPranchas()
    c.modelo_carimbo = "Escritório"
    p = fl.papel_da_folha(f, c)
    dados = cb.dados_do_carimbo(projeto, ed, f, c)
    dados["revisoes"] = [("R00", "19/12/2026", "Emissão inicial da prancha"), ("R01", "20/12/2026", "Revisão")]
    x0, y0 = p.carimbo[0], p.carimbo[1]
    base, topo, passo, n = te.REVISOES
    fig, ax = plt.subplots(figsize=(10, 2.2), dpi=150)
    for x in te.colunas_das_revisoes():
        ax.plot([x, x], [base, topo + passo * n], color="k", lw=0.8)
    for y in [base, topo] + [topo + passo * (k + 1) for k in range(n)]:
        ax.plot([0, 175], [y, y], color="k", lw=0.8)
    for e in cb.desenhar(p, dados, c):
        if e.tipo == "texto" and e.campo in ("revisoes", "desenhista"):
            x, y = e.pontos[0][0] - x0, e.pontos[0][1] - y0
            polis, _ = fr.tracos_do_texto(e.texto, e.altura)
            for traco in polis:
                ax.plot([x + a for a, _ in traco], [y + b for _, b in traco], color="k", lw=0.6)
            ax.plot([x, x + fr.largura_do_texto(e.texto, e.altura)], [y - 0.4, y - 0.4], color="r", lw=0.5)
    ax.set_aspect("equal")
    ax.set_xlim(-2, 177)
    ax.set_ylim(base - 2, topo + passo * n + 2)
    ax.axis("off")
    ax.set_title("Revisões no template (traço vermelho = largura real do texto)", fontsize=8)
    fig.savefig(sys.argv[1], bbox_inches="tight")


if __name__ == "__main__":
    main()
