"""Medida de desempenho do editor 2D (P.1e3, condição de revisão do ADR-0007: até 100 ms por edição com 16 mil
traços). Abre um documento de linhas soltas na vista do documento e mede, em ms, a abertura e cada edição (seleção,
mover, desfazer, refazer), já com o primeiro snap do cursor depois dela (as referências se refazem sob demanda).

Uso: python tools/medir_editor_2d.py [número de traços]   (padrão 16000; no Windows, sem QT_QPA_PLATFORM)
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LIMITE_MS = 100.0


def medir(n: int = 16000, repeticoes: int = 5) -> dict[str, float]:
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QApplication

    from estructo.desenho import comandos_documento as cd
    from estructo.desenho import documento as dd
    from estructo.desenho.detalhes_tipicos import Primitiva
    from estructo_ui.desenho2d import documento_vista as dv

    app = QApplication.instance() or QApplication([])
    doc = dd.DocumentoDesenho(escala=50)
    for i in range(n):                    # traços em X, dois por célula de 10 cm: cruzamentos para o snap Interseção
        c = i // 2
        x, y = (c % 200) * 0.1, (c // 200) * 0.1
        pontos = [(x, y), (x + 0.08, y + 0.05)] if i % 2 == 0 else [(x, y + 0.05), (x + 0.08, y)]
        doc.objetos.append(dd.ObjetoDesenho(1, Primitiva("Linha", pontos), id=f"o{i}"))
    t = time.perf_counter()
    vista = dv.VistaDocumento(doc)
    vista.resize(1200, 800)
    vista.show()
    app.processEvents()
    tempos = {"abrir": (time.perf_counter() - t) * 1000}
    vista.selecionar(["o100"])
    cursor = QPointF(600, 400)
    acoes = {"selecionar": lambda: vista.selecionar(["o200"]), "mover": lambda: vista.comando(cd.mover, 0.01, 0.0),
             "desfazer": vista.desfazer, "refazer": vista.refazer}
    for nome, acao in acoes.items():
        medidas = []
        for _ in range(repeticoes):
            t = time.perf_counter()
            acao()
            vista.ponto_do_cursor(cursor)          # o primeiro snap depois da edição refaz as referências
            app.processEvents()
            medidas.append((time.perf_counter() - t) * 1000)
        tempos[nome] = max(medidas)
    vista.close()
    return tempos


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 16000
    tempos = medir(n)
    for nome, ms in tempos.items():
        marca = "" if nome == "abrir" else ("  ok" if ms <= LIMITE_MS else "  ACIMA DO LIMITE")
        print(f"{nome:<10} {ms:8.1f} ms{marca}")
