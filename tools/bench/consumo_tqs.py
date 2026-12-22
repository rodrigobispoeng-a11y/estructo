"""Fôrma e concreto da planta de fôrmas do Estructo × «Quantitativos» do <planta>.LST do TQS (D-2370, 19/12/2026).

Uso: python -m tools.bench.consumo_tqs <pasta da obra TQS> <prefixo do pavimento, ex. 02> [--png tabela.png]
Importa a obra como a emissão em lote (`tools.emitir_obra.importar`), lista por elemento a fôrma e o concreto do
Estructo ao lado dos do TQS e, com --png, desenha a tabela «CONSUMO PREVISTO DE MATERIAIS» da planta.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path


def ler_lst(caminho: Path) -> dict:
    """{elemento: (fôrma m², concreto m³)} da seção «Quantitativos» do LST da planta."""
    saida = {}
    for linha in caminho.read_text(encoding="latin1").splitlines():
        m = re.match(r"\s+((?:VP?|P|L)\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", linha)
        if m:
            saida[m.group(1)] = (float(m.group(3)), float(m.group(4)))
    return saida


def desenhar(q, png: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from estructo.desenho import quantitativos_planta as qp
    fig, ax = plt.subplots(figsize=(9, 2.4), dpi=150)
    for t in qp.tracos_da_tabela(q, (0.0, 0.0), 50):
        if t.tipo == "linha":
            for pl in t.pontos:
                pts = list(pl) + ([pl[0]] if t.fechada else [])
                ax.plot([p[0] for p in pts], [p[1] for p in pts], color="black", lw=0.8)
        elif t.tipo == "texto":
            (x, y), = t.pontos[0]
            ax.text(x, y, t.texto, fontsize=9, va="baseline")
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(png, bbox_inches="tight")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("pavimento")
    ap.add_argument("--png")
    a = ap.parse_args()
    from estructo.desenho import quantitativos_planta as qp
    from tools.emitir_obra import importar
    _projeto, ed, _avisos = importar(a.pasta, "OBRA")
    pav = next(p for p in ed.pavimentos if p.nome.upper().startswith(a.pavimento.upper()))
    q = qp.quantitativos_do_pavimento(ed, pav.id)
    pasta_pav = next(Path(a.pasta).glob(f"{a.pavimento}*/"))
    tqs = ler_lst(pasta_pav / f"{pasta_pav.name}.LST")
    nomes = {x.id: x.nome for x in (*pav.vigas, *pav.lajes, *ed.pilares)}
    for g, f, c in q.linhas:
        print(f"{g:10s} fôrma {f:8.2f} m²  concreto {c:7.2f} m³")
    for e in sorted(qp.quantitativos_por_elemento(ed), key=lambda e: (e.tipo, str(nomes.get(e.elemento_id)))):
        if e.pavimento_id != pav.id:
            continue
        n = nomes.get(e.elemento_id)
        f_t, c_t = tqs.get(n, (float("nan"), float("nan")))
        print(f"{e.tipo:6s} {str(n):7s} fôrma {e.forma:7.2f} × {f_t:7.2f}   concreto {e.concreto:6.2f} × {c_t:6.2f}")
    if a.png:
        desenhar(q, a.png)


if __name__ == "__main__":
    main()
