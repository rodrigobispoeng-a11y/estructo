"""Capturas da MET.25s: o pórtico da MET.25n com a viga por chapa parafusada num pilar TR (P1) e soldada num pilar TC (P2), na aba «Soldas» e nos cordões do tubo redondo em 3D.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met25s.py <pasta>"""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met25n as base

CARGA = 6.0                      # kN/m na viga


def montar():
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    g = base.montar(False)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p1, p2, viga = g.e.barras_metalicas
    viga.carga_permanente = CARGA
    h = cm.Historico(g.projeto)
    p1.perfil, p2.perfil = "TQ 250 × 12,50", "TC 273,00 × 12,50"
    h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p1.id, viga.id], {"espessura": 16.0, "perna": 8.0, "sobra_cima": 80.0, "sobra_baixo": 80.0})))
    h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p2.id, viga.id], {"misula": lgm.SEM_MISULA, "perna": 8.0})))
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
        t.selectRow(r)
        for _ in range(8):
            app.processEvents()
        j.grab().save(str(pasta / f"met25s-soldas-{r + 1}.png"))


def cordoes(pasta: Path) -> None:
    """A ponta da viga no tubo redondo, vista de frente e de cima, com os cordões que a conta e o desenho usam."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from estructo.aplicacoes import soldas_no_desenho as sd
    from estructo.geometria import pecas_de_aco as pa
    g = montar()
    p2, viga = g.e.barras_metalicas[1:]
    s = next(s for s in g.e.soldas_metalicas if p2.id in s.ids)
    linhas = sd._vistas(g.e, [s])[0].linhas
    fig, eixos = plt.subplots(1, 2, figsize=(11, 6))
    for q in pa.prismas(g.e, {p2.id, viga.id}):
        for f in q.faces:
            if q.id == viga.id:
                eixos[0].fill(1000 * f[:, 1], 1000 * f[:, 2], fc="none", ec="#8899aa", lw=0.6)
            eixos[1].fill(1000 * f[:, 0], 1000 * f[:, 1], fc="none", ec="#8899aa", lw=0.6)
    for a, b in linhas:
        eixos[0].plot([1000 * a[1], 1000 * b[1]], [1000 * a[2], 1000 * b[2]], c="#d03030", lw=2.5)
        eixos[1].plot([1000 * a[0], 1000 * b[0]], [1000 * a[1], 1000 * b[1]], c="#d03030", lw=2.5)
    a = [1000 * c for c in linhas[0][0]]
    eixos[0].set(title="De frente para o tubo (mm)", xlim=(a[1] - 250, a[1] + 250), ylim=(a[2] - 420, a[2] + 420))
    eixos[1].set(title="De cima (mm)", xlim=(a[0] - 250, a[0] + 250), ylim=(a[1] - 250, a[1] + 250))
    for e in eixos:
        e.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(pasta / "met25s-cordoes.png", dpi=150)
    print(len(linhas), "cordões", round(sum(((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2) ** 0.5 for p, q in linhas) * 1000), "mm")


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    soldas(Path(sys.argv[1]))
    cordoes(Path(sys.argv[1]))
