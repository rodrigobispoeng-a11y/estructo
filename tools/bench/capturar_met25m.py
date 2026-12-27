"""Capturas da MET.25m (ponta da mesa da mísula em bisel) e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25m.py <pasta>
Só a prancha: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met25m.py <pasta> prancha"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar(em_bisel=None):
    """O pórtico da AS.4h, com os dois joelhos; `em_bisel`: se a mísula já está lançada, e como."""
    from test_joelho_e_cumeeira_as4h import fazer, lgm, portico
    g = portico()
    if em_bisel is not None:
        for pilar, viga in ((g.C1, g.V1), (g.C2, g.V2)):
            fazer(g, lgm.JOELHO, pilar, viga, **valores(em_bisel))
    return g


def valores(em_bisel: bool) -> dict:
    from estructo.modelo import ligacoes_modelo as lgm
    return {"espessura": 16.0, "misula": lgm.MISULA_EMBAIXO, "misula_h": 300.0, "misula_l": 900.0, "misula_b": 165.0, "misula_tf": 12.5, "misula_tw": 6.3, "misula_bisel": em_bisel}


def no_3d(pasta: Path) -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.definir_projeto(montar(False).projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    x = next(q for q in e.ligacoes_metalicas if q.tipo == lgm.JOELHO)
    mesa = next(c for c in e.chapas_metalicas if c.id == x.criadas["MM1"])
    fundo = min((mesa.ponto(*p) for p in mesa.contorno), key=lambda p: p[0])
    quadros: list[tuple[Image.Image, int]] = []

    def perto(ponto, escala: float, giro: float, altura: float) -> None:
        q = vista.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = ponto, escala

    def foto(nome: str = "", ms: int = 1500) -> None:
        QTest.qWait(700)
        arquivo = pasta / (f"met25m-{nome}.png" if nome else "quadro.png")
        app.primaryScreen().grabWindow(vista.winId()).save(str(arquivo))
        quadros.append((Image.open(arquivo).convert("RGB").resize((1218, 672), Image.Resampling.LANCZOS), ms))
        if not nome:
            arquivo.unlink()

    no = (0.45, fundo[1], fundo[2] + 0.18)
    perto(no, 700.0, 270.0, 0.0)
    foto()
    junto = (fundo[0] + 0.03, fundo[1], fundo[2])
    perto(junto, 5200.0, 270.0, 0.0)
    foto("1-no-esquadro", 2500)
    perto(no, 700.0, 270.0, 0.0)
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada_3d(mesa.id, False)  # noqa: SLF001
    foto(ms=1200)
    vista._mostrar_ligacao(x)  # noqa: SLF001
    campo = vista.painel_ligacao.campos["misula_bisel"]
    campo.setChecked(True)
    area = next(w for w in vista.painel_ligacao.findChildren(QScrollArea))
    area.ensureWidgetVisible(campo, 0, 250)
    foto("2-painel", 2500)
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada_3d("", False)  # noqa: SLF001
    foto()
    perto(junto, 5200.0, 270.0, 0.0)
    foto("3-em-bisel", 3000)
    paleta = [q.quantize(128, dither=Image.Dither.NONE) for q, _ in quadros]
    paleta[0].save(pasta / "met25m-uso.gif", save_all=True, append_images=paleta[1:], duration=[ms for _, ms in quadros], loop=0)


def prancha(pasta: Path) -> None:
    from capturar_pre11d import png
    from PySide6.QtWidgets import QApplication

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    g = montar(True)
    p, e = g.projeto, g.e
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    f = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += f.novas
    cm.aplicar(e, f.diferenca)
    tmp = Path(tempfile.mkdtemp())
    for k, x in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, x, tmp / "f.pdf", p.criterios_pranchas)
        print(k, x.titulo, x.formato)
        png(tmp / "f.pdf", pasta / f"met25m-folha-{k}.png", 200)


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    (prancha if sys.argv[2:] == ["prancha"] else no_3d)(Path(sys.argv[1]))
