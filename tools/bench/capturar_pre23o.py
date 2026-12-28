"""Capturas da PRE.23o: a ligação da capa com o topo do pilar que termina no piso, na planta do diafragma, na fôrma e na armação do pilar.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre23o.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png  # noqa: E402
from capturar_pre23j import montar  # noqa: E402


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar, ligacoes_do_pilar, pilares_do_modelo
    from estructo.aplicacoes import peca_pre_moldada_armadura as pa
    from estructo.colisao import colocacao, propostas
    from estructo.desenho import saida_folha
    from estructo.lajes import diafragma_pre
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = montar(parede=0.50)
    docs, avisos = detalhar.gerar(p, e, ("diafragma", "pecas"))
    p4 = next(q.id for q in e.pilares if q.nome == "P4")
    esforcos = [x for x in pilares_do_modelo.esforcos_do_dimensionamento(p, e)[0] if x.pilar == p4]     # um pilar basta e a conta fica curta
    armados, mais, _feitos = pa.documentos(e, esforcos, ligacoes=ligacoes_do_pilar.do_modelo(p, e, diafragmas=diafragma_pre.do_modelo(p, e)))
    print("\n".join([*avisos, *mais]))
    c = colocacao.do_documento(armados[0])
    itens = propostas.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens
    print("ferros em 3D:", len(c.barras), "barras; classes de colisão:", sorted({(i[0] if isinstance(i, tuple) else i.ocorrencia).classe for i in itens}))
    nomes = {f"armacao-{d.nome.replace(' ', '-')}": d for d in armados}
    for d in docs:
        tipo = "planta" if d.aplicacao["tipo"] == "diafragma" else "forma"
        if tipo == "planta" or d.nome.startswith("P"):
            nomes[f"{tipo}-{d.nome.replace(' ', '-')}"] = d
    tmp = Path(tempfile.mkdtemp())
    for nome, doc in nomes.items():
        print(nome, doc.escala)
        saida_folha.exportar_pdf_documento(doc, tmp / "d.pdf")
        png(tmp / "d.pdf", pasta / f"pre-23o-{nome}.png", 170)
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
