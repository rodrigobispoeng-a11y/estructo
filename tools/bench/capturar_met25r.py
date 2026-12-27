"""Capturas da MET.25r (viga na parede do pilar de tubo retangular): o pórtico da MET.25n com dois pilares TQ 250, de paredes 12,5 e 8 mm.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met25r.py <pasta>"""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met25n as base

CARGA = 6.0                      # kN/m na viga
PAREDES = "TQ 250 × 12,50", "TQ 250 × 8,00"


def montar():
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    g = base.montar(False)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    *pilares, viga = g.e.barras_metalicas
    viga.carga_permanente = CARGA
    h = cm.Historico(g.projeto)
    for p, perfil in zip(pilares, PAREDES):
        p.perfil = perfil
        h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, viga.id], {"misula": lgm.SEM_MISULA, "perna": 8.0})))
    return g


def soldas(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = montar()
    j = JanelaPecasEConjuntos(g.projeto, g.e, lambda d: False)
    j.abas.setCurrentIndex(1)
    assert j.verificar(), j.nota.text()
    j.resize(1500, 900)
    j.show()
    t = j.tabela
    for r in range(t.rowCount()):
        texto = " ".join(t.item(r, c).text() for c in range(t.columnCount()) if t.item(r, c))
        print(texto)
        for pilar in ("P1", "P2"):
            if pilar in texto and "V1" in texto:
                t.selectRow(r)
                for _ in range(8):
                    app.processEvents()
                j.grab().save(str(pasta / f"met25r-soldas-{pilar}.png"))


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    soldas(Path(sys.argv[1]))
